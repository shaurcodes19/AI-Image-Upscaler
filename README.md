<p align="center">
  <img src="assets/icon.png" alt="AI-Image_Upscaler Logo" width="300"/>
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
    <img src="https://img.shields.io/badge/License-BSD%203--Clause-blue.svg" alt="License"/>
  </a>
</p>



---

# AI Image Upscaler
### A desktop application built with Python for intelligently upscaling and enhancing images using state-of-the-art AI models. This tool is designed to provide high-quality image upscaling with a simple, user-friendly graphical interface.

---

## <kbd>🚀 - Features </kbd>

* **High-Quality Upscaling**: Uses the powerful Real-ESRGAN model to enhance general images with superior detail.  
  <img src="assets/comparison2.png" alt="High-Quality Upscaling" width="300"/>


* **Face Restoration**: Integrates GFPGAN to intelligently enhance and restore faces in images.  
  <img src="assets/comparison1.png" alt="Face Restoration" width="300"/>


* **Intuitive GUI**: Modern two-panel user-friendly design built with **PyQt5**, adapts to all screen sizes.

* **Theme Switching**: Supports both light and dark themes for a comfortable user experience.  
  <img src="assets/theme_transition.gif" alt="Theme Switching" width="300"/>

---

## <kbd>📦 - Installation </kbd>

1. Make sure you have **Python 3.8** or newer.
2. To get started, first clone this repository to your local machine.

   ```bash
   git clone https://github.com/shaurcodes19/AI-Image-Upscaler.git
   cd AI-Image-Upscaler
   ```

3. Next, it's highly recommended to use a virtual environment to manage dependencies.

   ```bash
   # Create and activate a virtual environment
   python -m venv .venv

   # On Windows:
   .venv\Scripts\activate

   # On macOS/Linux:
   source .venv/bin/activate
   ```
4. Now, install the required Python packages.

   ```bash
   pip install -r requirements.txt
   ```

5. Finally, go to [PyTorch](https://pytorch.org/get-started/locally/), choose your setup, copy the install command, and run it in your terminal. Example:

   ```bash
   pip3 install torch torchvision --index-url https://download.pytorch.org/whl/cu129
   ```

---

## <kbd>⚙️ - Usage ️</kbd>

1. After installation, simply run the main Python script to launch the application.

   ```bash
   python main.py
   ```

---

## <kbd>🤝 - Contributing</kbd>

1. Fork the repo
2. Create a feature branch

   ```bash
   git checkout -b feature/AmazingFeature
   ```
3. Commit changes

   ```bash
   git commit -m "feat: Add AmazingFeature"
   ```
4. Push branch and open a Pull Request 

   ```bash
   git push origin feature/AmazingFeature
   ```

---

## <kbd>💖 - Credits and Acknowledgements</kbd>

This project would not be possible without the incredible work of the open-source community.  
Special thanks to the following projects:

**[Real-ESRGAN](https://github.com/xinntao/Real-ESRGAN)**  
- Used for general-purpose image upscaling.
- **License**: [BSD 3-Clause License](https://opensource.org/licenses/BSD-3-Clause)  
- **Paper**: [Real-ESRGAN: Training Real-World Blind Super-Resolution with Pure Synthetic Data](https://arxiv.org/abs/2107.10833)  

**[GFPGAN](https://github.com/TencentARC/GFPGAN)**  
- Used for face restoration and enhancement.
- **License**: [BSD 3-Clause License](https://opensource.org/licenses/BSD-3-Clause)  
- **Paper**: [Towards Real-World Blind Face Restoration with Generative Facial Prior](https://arxiv.org/abs/2101.04061)  

---

## <kbd>📜 - License</kbd>

This project is licensed under the **BSD 3-Clause License** — see the [LICENSE](LICENSE.md) file for details.

---

<p align="center">Made with ❤️ by <kbd><a href="https://github.com/shaurcodes19">Shaurjya Das</a></kbd></p>

