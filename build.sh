#!/bin/bash
set -e
pip install -r requirements.txt pyinstaller
pyinstaller --name Pacman --noconfirm \
  pac-man.py

cp assets -r dist/Pacman/
cp *.json dist/Pacman/
