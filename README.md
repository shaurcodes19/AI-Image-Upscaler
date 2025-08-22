<p align="center">
  <img src="assets/logo.png" alt="Pro4 Image Upscaler Logo" width="400"/>
</p>

<p align="center">AI-powered desktop application for intelligent image upscaling and enhancement.</p>

<p align="center">
  <a href="https://github.com/shaurcodes19/AI-Image-Upscaler" target="_blank" rel="noopener noreferrer">
    <img src="https://img.shields.io/github/stars/shaurcodes19/AI-Image-Upscaler?style=social" alt="GitHub Stars"/>
  </a>
  <a href="https://github.com/shaurcodes19/AI-Image-Upscaler" target="_blank" rel="noopener noreferrer">
    <img src="https://img.shields.io/github/forks/shaurcodes19/AI-Image-Upscaler?style=social" alt="GitHub Forks"/>
  </a>
  <a href="https://github.com/shaurcodes19/AI-Image-Upscaler/blob/main/LICENSE" target="_blank" rel="noopener noreferrer">
    <img src="https://img.shields.io/badge/License-MIT-green.svg" alt="License"/>
  </a>
</p>

<p align="center">
  <img src="assets/demo.gif" alt="Pro4 Image Upscaler Demo" width="800"/>
</p>

---

## ✨ Features

* **AI-Powered Upscaling**: Enhance image resolution with state-of-the-art models like **Real-ESRGAN** and **GFPGAN**.
* **Interactive Comparison Slider**: Drag a custom slider to compare original vs. upscaled images in real time.
* **Responsive UI**: Modern two-panel design built with **PyQt5**, adapts to all screen sizes.
* **Dynamic Theming**: Auto-detects light/dark system themes with smooth transitions.
* **Advanced Controls**: Choose upscale factors (2x, 4x, 8x), tile size, face enhancement, and presets.
* **Background Processing**: Non-blocking threaded execution keeps the UI smooth during long tasks.
* **Performance Monitor**: View CPU, GPU, and memory usage live while processing.
* **Customizable Shortcuts**: Built-in shortcut editor for workflow optimization.
* **Drag-and-Drop Support**: Quickly add images or batches with simple drag-and-drop.

---

## 💻 Tech Stack

* **Framework**: [PyQt5](https://pypi.org/project/PyQt5/)
* **Language**: Python 3.8+
* **AI Models**:

  * [Real-ESRGAN](https://github.com/xinntao/Real-ESRGAN) (general upscaling)
  * [GFPGAN](https://github.com/TencentARC/GFPGAN) (face enhancement)
* **Performance Monitoring**:

  * [psutil](https://github.com/giampaolo/psutil) (CPU/memory)
  * [GPUtil](https://github.com/anderskm/gputil) (GPU usage)
* **Configuration**: `QSettings` (cross-platform preferences)

---

## 🚀 Quickstart

### Prerequisites

* Python **3.8 or newer**

### Installation

```bash
# Clone the repository
git clone https://github.com/shaurcodes19/AI-Image-Upscaler.git
cd AI-Image-Upscaler

# (Optional) Create a virtual environment
python -m venv .venv
# On Windows:
.venv\Scripts\activate
# On macOS/Linux:
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### Run the Application

```bash
python main.py
```

---

## 🤝 Contributing

We welcome contributions!

1. Fork the repo
2. Create a feature branch

   ```bash
   git checkout -b feature/AmazingFeature
   ```
3. Commit changes

   ```bash
   git commit -m "feat: Add AmazingFeature"
   ```
4. Push branch

   ```bash
   git push origin feature/AmazingFeature
   ```
5. Open a Pull Request 🚀

---

## 📝 Credits

* **[Real-ESRGAN](https://github.com/xinntao/Real-ESRGAN)** — Image super-resolution model
* **[GFPGAN](https://github.com/TencentARC/GFPGAN)** — Face restoration model
* **[PyQt5](https://pypi.org/project/PyQt5/)** — GUI framework
* **[psutil](https://github.com/giampaolo/psutil)** — System resource monitoring
* **[GPUtil](https://github.com/anderskm/gputil)** — GPU usage utility

---

## 📜 License

This project is licensed under the **MIT License** — see the [LICENSE](LICENSE) file for details.

---

<p align="center">Made by <a href="https://github.com/shaurcodes19">Shaurjya Das</a></p>
