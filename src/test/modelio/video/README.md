# The demo video: MYRTUS branding and narration

`test_blank_project.py` with `TD_VIDEO=<folder>` records the raw demo (`tosca-designer-blank-project-raw.mp4`) and
its caption timings (`tosca-designer-blank-project-events.json`). The scripts here turn them into the published
video: MYRTUS-branded, with a spoken narration. Windows only (Calibri, the SAPI voice); ffmpeg from `MAT_FFMPEG` or
the PATH.

1. **Branding**: title and end cards with the MYRTUS logo, the colours of the MYRTUS presentation template (navy
   `#00334D`, slate `#335B74`, cyan `#27CED7`, Calibri), the EU emblem and the funding notice (grant 101135183);
   captions in a navy bar with the MYRTUS flower. Same timeline as the test's own video (title 3.5 s, end card 7 s).

   ```
   python brand_video.py <raw.mp4> <events.json> branded.mp4 assets "The exported CSAR" "<end card line>" ...
   ```

   The end card lines are the ones the test prints at the end of the run (the CSAR, its files, the node types).

2. **Narration**: `narration.tsv` holds one line per caption: start, end (seconds in the branded video, that is the
   caption time + 3.5 s) and the text. Retime it from the events file of each new recording, and check every line
   fits (its .wav must not be longer than end - start). The text says "Tosca", which the voice pronounces as a word;
   everything shown on screen says "TOSCA".

   ```
   powershell -File synth.ps1 -Dir <folder with narration.tsv>      # lineN.wav, local voice "Microsoft George"
   python voiceover.py branded.mp4 <that folder> tosca-designer-blank-project.mp4
   ```

   The voice is a local Windows voice: no text leaves the machine.

`assets/`: `logo.png` (MYRTUS logo with its name), `flower.png` (the MYRTUS flower), `eu.jpg` ("Funded by the
European Union"), as published on [myrtus-project.eu](https://myrtus-project.eu/). MYRTUS is funded by the European
Union, by grant No. 101135183.
