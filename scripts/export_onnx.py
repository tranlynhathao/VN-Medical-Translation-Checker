"""Export a seq2seq checkpoint to the two ONNX files Transformers.js loads, without writing full-precision files.

    python scripts/export_onnx.py MODEL_DIR OUT_DIR [--mode int8|int8-channel|q4] [--encoder-mode MODE]

The full-precision graphs are kept in memory, the two decoders are merged there, and only the quantised
files are written to OUT_DIR/onnx/, next to the tokenizer files.
"""

import argparse
import gc
import io
import shutil
from pathlib import Path


def graph(model, config):
    """One ONNX graph of `model` as a protobuf object, built the way optimum builds it."""
    import onnx
    import torch

    outputs = config.outputs
    dummy = config.rename_ambiguous_inputs(config.generate_dummy_inputs(framework="pt"))
    buffer = io.BytesIO()
    with torch.no_grad(), config.patch_model_for_export(model, model_kwargs=dummy):
        ordered = config.ordered_inputs(model)
        # Axes go by the renamed input names (input_ids, encoder_attention_mask), not by config.inputs.
        axes = {**ordered, **outputs}
        torch.onnx.export(
            model,
            (dummy,),
            buffer,
            input_names=list(ordered),
            output_names=list(outputs),
            dynamic_axes=axes,
            opset_version=17,
            do_constant_folding=True,
            dynamo=False,
        )
    return onnx.load_model_from_string(buffer.getvalue())


def quantise(proto, path: Path, mode: str) -> None:
    import onnx
    from onnxruntime.quantization import QuantType, quantize_dynamic

    if mode == "q4":
        from onnxruntime.quantization.matmul_nbits_quantizer import MatMulNBitsQuantizer

        quantiser = MatMulNBitsQuantizer(proto, bits=4, block_size=32, is_symmetric=True)
        quantiser.process()
        onnx.save(quantiser.model.model, path)
        return
    quantize_dynamic(
        proto, path, per_channel=mode == "int8-channel", weight_type=QuantType.QInt8, extra_options={"EnableSubgraph": True, "MatMulConstBOnly": True}
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--mode", default="int8", choices=["int8", "int8-channel", "q4"])
    args = parser.parse_args()

    from optimum.exporters.onnx.model_configs import T5OnnxConfig
    from optimum.onnx import graph_transformations
    from transformers import AutoModelForSeq2SeqLM

    model = AutoModelForSeq2SeqLM.from_pretrained(args.model, attn_implementation="eager").eval()
    base = T5OnnxConfig(model.config, task="text2text-generation")
    (args.out / "onnx").mkdir(parents=True, exist_ok=True)

    encoder = graph(model.get_encoder(), base.with_behavior("encoder"))
    quantise(encoder, args.out / "onnx/encoder_model_quantized.onnx", args.mode)
    del encoder
    gc.collect()

    first = graph(model, base.with_behavior("decoder", use_past=True, use_past_in_inputs=False))
    again = graph(model, base.with_behavior("decoder", use_past=True, use_past_in_inputs=True))
    del model
    gc.collect()
    # merge_decoders saves its result even when no path is given; keep it in memory.
    graph_transformations.check_and_save_model = lambda model, save_path: None
    merged = graph_transformations.merge_decoders(first, again, strict=False)
    del first, again
    gc.collect()
    quantise(merged, args.out / "onnx/decoder_model_merged_quantized.onnx", args.mode)

    import onnxruntime

    for f in (args.out / "onnx").glob("*.onnx"):
        onnxruntime.InferenceSession(f, providers=["CPUExecutionProvider"])  # fails here, not in a browser
    for name in ["config.json", "generation_config.json", "tokenizer.json", "tokenizer_config.json", "special_tokens_map.json"]:
        if (args.model / name).exists():
            shutil.copyfile(args.model / name, args.out / name)
    for f in sorted((args.out / "onnx").glob("*.onnx")):
        print(f"{f.name}: {f.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
