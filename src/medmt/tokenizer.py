"""envit5 ships a BPE tokenizer.json that transformers 5 cannot rebuild through its T5 class."""

from pathlib import Path


def load_tokenizer(folder: Path):
    from transformers import AutoTokenizer, PreTrainedTokenizerFast

    if (Path(folder) / "spiece.model").exists() or "envit5" in Path(folder).name:
        return PreTrainedTokenizerFast(tokenizer_file=str(Path(folder) / "tokenizer.json"), eos_token="</s>", pad_token="<pad>", unk_token="<unk>")
    return AutoTokenizer.from_pretrained(folder)
