from types import SimpleNamespace

import pytest
from PIL import Image

from lekhaguard import patram


@pytest.mark.parametrize(
    "last,truncated", [(100265, False), (100257, False), (123, True)]
)
def test_author_template_and_suffix(monkeypatch, last, truncated):
    """Fake model, no model output or GPU claims."""
    from contextlib import nullcontext
    import sys

    class Batch(dict):
        def to(self, device):
            assert device == "cuda:0"
            return self

    class Output:
        shape = (1, 2)

        def __getitem__(self, key):
            if key == (0, -1):
                return last
            assert key == (slice(None), slice(3, None))
            return self

    class Processor:
        @property
        def tokenizer(self):
            return self

        def apply_chat_template(self, messages, **opts):
            assert messages == [
                {
                    "role": "user",
                    "content": [
                        {"type": "image"},
                        {"type": "text", "text": "question"},
                    ],
                }
            ]
            assert opts == dict(tokenize=False, add_generation_prompt=True)
            return "<|image|>question"

        def __call__(self, text, images, return_tensors):
            assert text == "<|image|>question" and return_tensors == "pt"
            assert len(images) == 1 and images[0].mode == "RGB"
            return Batch(input_ids=SimpleNamespace(shape=(1, 3)))

        def post_process_image_text_to_text(self, suffix):
            assert suffix.shape == (1, 2)
            return [" {} "]

    def generate(**kwargs):
        assert kwargs["do_sample"] is False and kwargs["max_new_tokens"] == 2
        return Output()

    monkeypatch.setitem(
        sys.modules, "torch", SimpleNamespace(inference_mode=nullcontext)
    )
    model = SimpleNamespace(
        generate=generate,
        device="cuda:0",
        generation_config=SimpleNamespace(eos_token_id=[100257, 100265]),
    )
    out = patram.PatramReader(Processor(), model).generate(
        Image.new("L", (40, 40)), "question", 2
    )
    assert out == patram.Generation("{}", 3, 2, truncated)


def test_changed_source_never_imported(monkeypatch, tmp_path):
    file = tmp_path / "model.py"
    file.write_text("changed")
    monkeypatch.setattr("huggingface_hub.hf_hub_download", lambda *a, **kw: str(file))
    with pytest.raises(patram.Unavailable, match="file changed"):
        patram.verify_source()
