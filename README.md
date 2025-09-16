# Goofy Ahh Cranker
A playful Windows tray app that lets you control your system volume by "cranking" a valve wheel. Don't overcrank it though!

Features
- Crank the valve to increase volume with inertia and decay.
- Animated wheel with interactive spokes and handle.
- Sound effects for cranking and overcranking (explosion).
- Tray icon for quick access and exit.
- Spare crank animation when you explode the valve.

# Requirements
- Python 3.7+
- Windows OS
=================================================================================================================================
# The following Python packages:
- tkinter
- Pillow
- pystray
- pycaw
- comtypes
- pygame

# Installation
Clone this repository and then install the dependencies:
`pip install pillow pystray pycaw comtypes pygame`

Ensure the following files exist in your `soundfile` folder:
cranking.mp3
overcranked.mp3

## Note: The Soundfile folder should be in the same directory as the script.
# Usage
Run the main script:


`python volume.py`
A tray icon will appear. Right Click and then press "Open Valve Crank" to bring up the crank window. Drag the handle clockwise to increase the volume. Overcrank for a surprise!
