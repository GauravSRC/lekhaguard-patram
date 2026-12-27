"""Pinned, image-only Transformers adapter for the reviewed Patram 1.5 release."""

from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from typing import Protocol
from time import perf_counter
from . import diagnostics as diag
from .wire import prompt as prompt, allowed, FREE, GRAMMAR, settings

from PIL import Image

from .contracts import MODEL, REV


class Unavailable(RuntimeError):
    pass


class JournalMismatch(Unavailable):
    pass


@dataclass
class Generation:
    text: str
    input_tokens: int
    output_tokens: int
    truncated: bool = False
    preprocessing_ms: int = 0
    generation_ms: int = 0
    decode_ms: int = 0


class Reader(Protocol):
    def generate(
        self, image: Image.Image, prompt: str, max_tokens: int
    ) -> Generation: ...


def access():
    from huggingface_hub import get_token, hf_hub_download

    if not get_token():
        raise Unavailable("HF_TOKEN missing from secret store")
    try:
        hf_hub_download(MODEL, "config.json", revision=REV, token=True)
    except Exception as e:
        raise Unavailable("Patram access check failed: " + type(e).__name__) from None


# Reviewed source at REV. The integrated processor imports the video helper
# even for still images. We never accept paths, URLs or video as model inputs.
REVIEWED_REVISION = "02bef1fe7f87ee19288aacca852a7314567e3d96"
REVIEWED_FILES = {
    "configuration_patram15.py": "c1dd6bd386711cd6ffc7f1fe21400a072ce25dbd7759de5b7ae4dbf37191ed6d",
    "image_processing_patram15.py": "0593eae724a3249930e8d4b4fdbd8ef4cf76b6177253effecbf8e332f1ca1504",
    "modeling_patram15.py": "c5b8fcd7c7a8b39085ae2f905bef717e10a7544b39d65aa56c171375462c8275",
    "processing_patram15.py": "7792b35d2221507eae224695cd16426b888aac3a8ee8243eb4c76865b0550265",
    "video_processing_patram15.py": "86260ac3f3f03aa0ceed601f06ec64b9fc572804b83c76b7f2d5eef3c1958609",
    "vision_ops_patram15.py": "ca428a5da4781b1cbf53b54857d738c612d35acd47bc43dbb0d96da4b63d5d08",
}


def verify_source():
    if REV != REVIEWED_REVISION or MODEL != "bharatgenai/Patram1.5-7B":
        raise Unavailable("Model or code revision is outside the reviewed release")
    from huggingface_hub import hf_hub_download

    for name, expected in REVIEWED_FILES.items():
        path = Path(hf_hub_download(MODEL, name, revision=REV, token=True))
        if sha256(path.read_bytes()).hexdigest() != expected:
            raise Unavailable("Reviewed Patram file changed: " + name)


@dataclass
class PatramReader:
    processor: object
    model: object

    grammar: object = None

    def inputs(self, image, question):
        with diag.phase("template"):
            content = [{"type": "image"}, {"type": "text", "text": str(question)}]
            rendered = self.processor.tokenizer.apply_chat_template(
                [{"role": "user", "content": content}],
                tokenize=False,
                add_generation_prompt=True,
            )
            if rendered.count("<|image|>") != 1 or rendered.index(
                "<|image|>"
            ) > rendered.index(str(question)):
                raise Unavailable("Unexpected Patram image template")
        with diag.phase("input_tensors"):
            batch = self.processor(
                text=rendered, images=[image.convert("RGB")], return_tensors="pt"
            )
        with diag.phase("placement", batch=batch):
            batch = batch.to(self.model.device)
            if "pixel_values" in batch:
                if not batch["pixel_values"].is_floating_point() or any(
                    batch[k].is_floating_point()
                    for k in (
                        "input_ids",
                        "attention_mask",
                        "image_token_pooling",
                        "image_grids",
                        "image_num_crops",
                    )
                ):
                    raise Unavailable("Unexpected image or metadata dtype")
                if any(
                    t.device != self.model.device
                    for t in batch.values()
                    if hasattr(t, "device")
                ):
                    raise Unavailable("Processor tensors on the wrong device")
            self.last_tensors = batch
            return batch

    def generate(self, image, prompt, max_tokens):
        import torch

        self.last_tensors = None
        self.last_decode = {
            "mode": getattr(prompt, "mode", FREE),
            "sample": False,
            "beams": 1,
            "limit": max_tokens,
        }
        start = perf_counter()
        with torch.inference_mode():
            inputs = self.inputs(image, prompt)
            used = inputs["input_ids"].shape[1]
            opts = {}
            with diag.phase("json_constraint", batch=inputs):
                if self.last_decode["mode"] == GRAMMAR:
                    opts["prefix_allowed_tokens_fn"] = allowed(
                        self.grammar, prompt.targets, prompt.version
                    )
                    self.last_decode.update(settings(opts["prefix_allowed_tokens_fn"]))
                elif self.last_decode["mode"] != FREE:
                    raise Unavailable("Unknown decoding mode")
            ready = perf_counter()
            with diag.phase("generate", batch=inputs):
                output = self.model.generate(
                    **inputs,
                    max_new_tokens=max_tokens,
                    do_sample=False,
                    num_beams=1,
                    use_cache=True,
                    return_dict_in_generate=False,
                    **opts,
                )
            generated = perf_counter()
            with diag.phase("suffix_decode", batch=inputs):
                suffix = output[:, used:]
                size = suffix.shape[1]
                eos = self.model.generation_config.eos_token_id
                stops = [eos] if isinstance(eos, int) else eos or []
                self.last_decode.update(
                    eos=stops,
                    output_head=getattr(self.grammar, "vocab_size", None),
                    last_id=int(suffix[0, -1]) if size else None,
                )
                truncated = size >= max_tokens and int(suffix[0, -1]) not in stops
                text = self.processor.post_process_image_text_to_text(suffix)[0].strip()
                return Generation(
                    text,
                    used,
                    size,
                    truncated,
                    round((ready - start) * 1000),
                    round((generated - ready) * 1000),
                    round((perf_counter() - generated) * 1000),
                )


def _options(precision, torch):
    if precision not in {"bf16", "fp16", "nf4_fp16"}:
        raise Unavailable("Unsupported precision")
    if precision == "bf16" and not torch.cuda.is_bf16_supported():
        raise Unavailable("Device 0 lacks BF16 support")
    opts = dict(
        device_map={"": 0},
        dtype=torch.bfloat16 if precision == "bf16" else torch.float16,
        use_safetensors=True,
        low_cpu_mem_usage=True,
    )
    if precision == "nf4_fp16":
        from transformers import BitsAndBytesConfig

        # The tower derives the pixel dtype from its patch projection weight.
        # Only quantize the decoder. A packed patch projection would cast pixels to uint8.
        opts["quantization_config"] = BitsAndBytesConfig(
            load_in_4bit=True,
            bnb_4bit_quant_type="nf4",
            bnb_4bit_compute_dtype=torch.float16,
            bnb_4bit_use_double_quant=True,
            llm_int8_skip_modules=["vision_tower", "adapter", "lm_head"],
        )
    return opts


def load_reader(precision: str) -> PatramReader:
    with diag.phase("access"):
        access()
    phase = "source_verification"
    try:
        verify_source()
        phase = "CUDA and Transformers initialization"
        import torch
        from transformers import AutoModelForImageTextToText, AutoProcessor

        if not torch.cuda.is_available():
            raise Unavailable("CUDA required for Patram")
        opts = _options(precision, torch)
        pinned = dict(
            revision=REV, code_revision=REV, trust_remote_code=True, token=True
        )
        phase = "pinned processor load"
        processor = AutoProcessor.from_pretrained(MODEL, **pinned)
        phase = "checkpoint download and " + precision + " load on cuda:0"
        model = AutoModelForImageTextToText.from_pretrained(
            MODEL, **pinned, **opts
        ).eval()
        phase = "device and precision checks"
        if (
            model.device.type != "cuda"
            or not model.model.vision_tower.patch_embedding.weight.is_floating_point()
        ):
            raise Unavailable("Unexpected Patram placement or vision precision")
        if precision == "nf4_fp16":
            from bitsandbytes.nn import Linear4bit

            if not any(
                isinstance(m, Linear4bit) for m in model.model.language_model.modules()
            ):
                raise Unavailable("No NF4 decoder projections loaded")
            for part in (model.model.vision_tower, model.model.adapter, model.lm_head):
                if any(isinstance(m, Linear4bit) for m in part.modules()):
                    raise Unavailable(
                        "Unexpected 4-bit projection outside the text decoder"
                    )
        phase = "tokenizer_grammar"
        from lmformatenforcer.integrations.transformers import (
            build_token_enforcer_tokenizer_data,
        )

        # The Patram embedding has extra image IDs outside the output head.
        size = model.lm_head.out_features
        stops = model.generation_config.eos_token_id
        if (
            size != 100278
            or not isinstance(stops, list)
            or set(stops) != {100257, 100265}
            or processor.tokenizer.eos_token_id not in stops
        ):
            raise Unavailable("EOS configuration mismatch")
        grammar = build_token_enforcer_tokenizer_data(
            processor.tokenizer, vocab_size=size
        )
        grammar.eos_token_id = list(model.generation_config.eos_token_id)
        return PatramReader(processor, model, grammar)
    except Exception as exc:
        diag.record(phase, exc)
        if isinstance(exc, Unavailable):
            raise
        # Never expose exception payloads containing signed download URLs.
        err = Unavailable(f"Patram {phase} failed ({type(exc).__name__})")
        err._lg_phase = phase
        raise err from None
