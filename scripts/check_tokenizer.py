"""Offline admission check using a locally authorized copy of the pinned processor. No weights."""

import argparse
import json
import os
from pathlib import Path
from hashlib import sha256
from types import SimpleNamespace

os.environ["CUDA_VISIBLE_DEVICES"] = ""
os.environ["HF_HUB_OFFLINE"] = "1"

import torch
from transformers import AutoProcessor
from lmformatenforcer.integrations.transformers import (
    build_token_enforcer_tokenizer_data,
)
from PIL import Image

from lekhaguard.patram import PatramReader, REVIEWED_FILES, REV
from lekhaguard.wire import LEGACY, COMPACT, allowed, compact, settings, parse


def main(root):
    for file, expected in REVIEWED_FILES.items():
        assert sha256((root / file).read_bytes()).hexdigest() == expected
    proc = AutoProcessor.from_pretrained(
        str(root.resolve()),
        trust_remote_code=True,
        local_files_only=True,
        revision=REV,
        code_revision=REV,
    )
    tok = proc.tokenizer
    eos = json.loads((root / "generation_config.json").read_text())["eos_token_id"]
    assert set(eos) == {100257, 100265} and tok.eos_token_id in eos
    head = 100278
    data = build_token_enforcer_tokenizer_data(tok, vocab_size=head)
    data.eos_token_id = eos
    print(
        "Stops in original regular token list",
        sorted(set(eos).intersection(t[0] for t in data.regular_tokens)),
    )
    reader = PatramReader(proc, SimpleNamespace(device=torch.device("cpu")), data)
    keys = ("invoice_id", "discount", "tax", "total")
    prompt = compact(keys, "invoice")
    batch = reader.inputs(Image.new("RGB", (1000, 1250), "white"), prompt)
    assert batch["pixel_values"].is_floating_point()
    assert all(
        not t.is_floating_point() for k, t in batch.items() if k != "pixel_values"
    )
    print({k: (tuple(v.shape), str(v.dtype)) for k, v in batch.items()})
    for version in (LEGACY, COMPACT):
        fn = allowed(data, keys, version)
        print(version, settings(fn))
        assert settings(fn) == (
            {"ordered": True, "spaces": 4}
            if version == COMPACT
            else {"ordered": False, "spaces": 12}
        )

        def walk(text, complete, fn=fn, version=version):
            ids = batch["input_ids"][0].tolist()
            for i, token in enumerate(tok.encode(text, add_special_tokens=False)):
                options = fn(0, torch.tensor(ids))
                assert options and min(options) >= 0 and max(options) < head, (
                    i,
                    len(options),
                    min(options),
                    max(options),
                )
                if version == COMPACT or i == 0:
                    assert not set(eos).intersection(options)
                if token not in options:
                    if not complete:
                        return False
                    raise ValueError((version, i, tok.decode([token])))
                ids.append(token)
            if complete:
                options = fn(0, torch.tensor(ids))
                assert set(eos) <= set(options) and max(options) < head
                print(
                    "Full dummy response admitted",
                    len(ids) - batch["input_ids"].shape[1],
                    "tokens, both EOS",
                )
            return True

        def claim(k, v, version=version):
            return {"label": k, "value": v} if version == LEGACY else f"{k}: {v}"

        obj = dict(
            kind="invoice",
            invoice_id=claim("Invoice #", "ZX-19/A.32"),
            discount=None,
            tax="unclear",
            total=claim("Total", "INR 78,031.96"),
        )
        parse(obj, keys, version)
        for separators in [(", ", ": "), (",", ":")]:
            walk(json.dumps(obj, separators=separators), True)
        assert walk('{"kind":"invoice","invoice_id":"ZX', False) == (version == COMPACT)
    print("CPU admission only. No model inference.")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("root", type=Path)
    main(cli.parse_args().root)
