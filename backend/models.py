#!/usr/bin/env python3
"""
models.py

Download and persist:
(1) a 4-bit quantized causal LM (via bitsandbytes)
(2) a sentence-transformers embedding model

SentenceTransformer models ALWAYS save to:
    models/sentence-transformers

Usage example:

python models.py \
    --hf-id "models/phi-2-4bit" \
    --out-dir models/phi2-4bit \
    --embed-id sentence-transformers/all-MiniLM-L6-v2 \
    --use-auth
"""

import argparse
import json
import os
import sys
import time
from pathlib import Path
from typing import Tuple

import torch
from transformers import AutoConfig, AutoTokenizer, AutoModelForCausalLM

# BitsAndBytes config import
try:
    from transformers import BitsAndBytesConfig
except Exception:
    from transformers.models.auto.modeling_auto import BitsAndBytesConfig  # fallback

# SentenceTransformer
try:
    from sentence_transformers import SentenceTransformer
except Exception:
    SentenceTransformer = None

DEFAULT_RETRY = 3
RETRY_DELAY = 5


def log(*args, **kwargs):
    print("[model-4bit+embed]", *args, **kwargs)


def ensure_dir(path: str):
    Path(path).mkdir(parents=True, exist_ok=True)


def save_manifest(out_dir: str, manifest: dict):
    with open(os.path.join(out_dir, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)


# ------------------------------
# 4-bit LM download + save
# ------------------------------
def download_and_save_4bit(hf_id: str, out_dir: str, use_auth: bool = False,
                           max_retries: int = DEFAULT_RETRY) -> Tuple[bool, str]:
    ensure_dir(out_dir)
    hf_token = os.environ.get("HF_TOKEN") if use_auth else None

    for attempt in range(1, max_retries + 1):
        try:
            log(f"Attempt {attempt}: downloading tokenizer for '{hf_id}' ...")
            tokenizer = AutoTokenizer.from_pretrained(
                hf_id, use_auth_token=hf_token, trust_remote_code=True
            )
            tokenizer.save_pretrained(out_dir)
            log("Tokenizer saved.")

            log("Loading model config...")
            config = AutoConfig.from_pretrained(
                hf_id, use_auth_token=hf_token, trust_remote_code=True
            )

            log("Preparing 4-bit NF4 quantization...")
            bnb_config = BitsAndBytesConfig(
                load_in_4bit=True,
                bnb_4bit_use_double_quant=True,
                bnb_4bit_quant_type="nf4",
                bnb_4bit_compute_dtype=torch.float16,
            )

            load_kwargs = dict(
                device_map="auto",
                quantization_config=bnb_config,
                trust_remote_code=True,
                use_auth_token=hf_token,
            )

            log(f"Downloading + loading '{hf_id}' in 4-bit...")
            model = AutoModelForCausalLM.from_pretrained(hf_id, **load_kwargs)

            log("Saving quantized model...")
            model.save_pretrained(out_dir, safe_serialization=False)

            manifest = {
                "hf_id": hf_id,
                "saved_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "quantization": {
                    "load_in_4bit": True,
                    "quant_type": "nf4",
                    "compute_dtype": "float16",
                },
            }
            save_manifest(out_dir, manifest)

            del model
            if torch.cuda.is_available():
                torch.cuda.empty_cache()

            return True, f"Saved 4-bit model '{hf_id}' -> {out_dir}"

        except Exception as exc:
            log(f"Error on attempt {attempt}: {exc}")
            if attempt < max_retries:
                time.sleep(RETRY_DELAY)
            else:
                return False, f"Failed to download '{hf_id}': {exc}"

    return False, f"Failed after retries: {hf_id}"


# ------------------------------
# SentenceTransformer download + save
# ALWAYS to: models/sentence-transformers
# ------------------------------
def download_and_save_sentence_transformer(hf_id: str, use_auth: bool = False) -> Tuple[bool, str]:
    embed_out = "models/sentence-transformer"  # <-- FIXED FOLDER
    ensure_dir(embed_out)

    if SentenceTransformer is None:
        return False, "Install with: pip install sentence-transformers"

    try:
        log(f"Loading SentenceTransformer '{hf_id}' ...")
        model = SentenceTransformer(hf_id)
        model.save(embed_out)

        manifest = {
            "hf_id": hf_id,
            "saved_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "type": "sentence-transformer",
        }
        save_manifest(embed_out, manifest)

        del model
        return True, f"Saved embedding model to {embed_out}"

    except Exception as exc:
        return False, f"Failed to save SentenceTransformer '{hf_id}': {exc}"


# ------------------------------
# Main Program
# ------------------------------
def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("--hf-id", required=False,
                        help="Causal LM for 4-bit quantization")
    parser.add_argument("--out-dir", required=False,
                        help="Output folder for 4-bit LM")
    parser.add_argument("--embed-id", required=False,
                        help="SentenceTransformer model ID")
    parser.add_argument("--use-auth", action="store_true",
                        help="Use HF_TOKEN for private models")
    parser.add_argument("--retries", type=int, default=DEFAULT_RETRY)

    args = parser.parse_args()

    anything_done = False

    # ---- 4-bit LM ----
    if args.hf_id:
        out_dir = args.out_dir or os.path.join("models", args.hf_id.replace("/", "_"))
        log(f"Downloading 4-bit LM: {args.hf_id} -> {out_dir}")
        ok, msg = download_and_save_4bit(args.hf_id, out_dir, use_auth=args.use_auth,
                                         max_retries=args.retries)
        log(msg)
        anything_done = anything_done or ok

    # ---- SentenceTransformer ----
    if args.embed_id:
        log(f"Downloading SentenceTransformer: {args.embed_id}")
        ok2, msg2 = download_and_save_sentence_transformer(args.embed_id, use_auth=args.use_auth)
        log(msg2)
        anything_done = anything_done or ok2

    if not anything_done:
        log("Nothing downloaded. Use --hf-id and/or --embed-id.")
        sys.exit(1)

    log("Downloads completed.")


if __name__ == "__main__":
    main()
