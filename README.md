# musicpal — music visualizer

A smooth, 60 FPS audio visualizer built on **numpy** and **pygame**,
with `sounddevice` for live mic capture and `soundfile` (libsndfile) for decoding
WAV / MP3 / OGG / FLAC / AIFF. Four switchable visual modes: **bars**, **circular**,
**waveform**, and **particles**.

## Install

```bash
pip install -r requirements.txt
```

On Linux, `sounddevice` requires PortAudio:

```bash
sudo apt install libportaudio2
```

## Run

```bash
python main.py --file songs/your-track.mp3

# Live microphone
python main.py --mic
```

Drag any supported audio file onto the window to load it, or press `O` to open
the in-window file picker (scans `songs/` and the current working directory).

## Controls

| Key     | Action                                     |
| ------- | ------------------------------------------ |
| `Space` | Play / pause                               |
| `← / →` | Seek ±5 s (file mode)                      |
| `1`–`4` | Bars / Circular / Waveform / Particles     |
| `M`     | Toggle microphone source                   |
| `O`     | Open file picker overlay                   |
| `C`     | Cycle color palette (Aurora / Ember)       |
| `F`     | Toggle fullscreen                          |
| `H`     | Toggle HUD                                 |
| `Esc`   | Quit                                       |

## Notes

- File mode decodes with `soundfile` (libsndfile) — WAV, MP3, OGG, FLAC, AIFF.
- Mic mode requires a working input device and PortAudio.
- Targets ~60 FPS at 1280×720 on a modern CPU; lower the window size if needed.

## Project layout

```
Musicpal/
├── main.py
├── requirements.txt
├── app/
│   ├── audio.py
│   ├── dsp.py
│   ├── palette.py
│   ├── hud.py
│   ├── post.py
│   └── visuals/
│       ├── base.py
│       ├── bars.py
│       ├── circular.py
│       ├── waveform.py
│       └── particles.py
└── songs/
```
