# Components and permissions

The owner retains rights to original code, synthetic examples and submission assets. No additional open-source licence for the owner's work has been selected. The public repository permits inspection. Check redistribution terms before reuse.

Patram's [model card](https://huggingface.co/bharatgenai/Patram1.5-7B) lists Apache-2.0 and gated access conditions. Obtain it directly. No weights or gated implementation files ship with this repository. [CORD attribution, transformations and licence](data_card.md) apply to annotations and benchmark evidence.

Main runtime dependencies include Python (PSF), Pydantic and pypdfium2 (MIT or dual licensing per distribution), PDFium (BSD-style with third-party notices), Pillow (HPND), NumPy (BSD), Matplotlib (PSF-derived), PyArrow (Apache-2.0), and PyYAML (MIT). Hugging Face Hub, Transformers, Accelerate and Gradio use Apache-2.0. PyTorch and torchvision use BSD-style terms. LM Format Enforcer supplies structural JSON constraints. Check its upstream licence and bitsandbytes notices with the actual GPU environment.

Next.js, React, Tailwind, Motion and Supabase JS use MIT terms, TypeScript uses Apache-2.0, Lucide icons use ISC with inherited MIT notices, Inter and Manrope use OFL, and the synthetic generator uses Matplotlib’s bundled DejaVu fonts under their included notices. Playwright is Apache-2.0, python-pptx is MIT, ReportLab is BSD-style. The recording uses local FFmpeg for encoding. No third-party executables, fonts, weights or dependency trees are distributed in the source ZIP. Preserve upstream notices when distributing bundled dependencies. See the lockfile for exact JavaScript packages.
