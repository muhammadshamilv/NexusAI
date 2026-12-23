# Decisions

## 2026-12-23: GLiNER test (ready-made baseline)
- Added `gliner` and `protobuf` to `ml/`. GLiNER needs protobuf to load its tokenizer.
- PyTorch 2.16 has no `torch.jit.script`, but transformers' DeBERTa code still calls it.
  The test script adds a small stand-in. Keep this in mind when training M4 and M2.
