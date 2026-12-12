# LinkThatArtist

Download an artist's album discography from MusicBrainz as MP3 files, sourced from the best available YouTube audio.

## Usage

```sh
python src/main.py "https://www.youtube.com/watch?v=xFYQQPAOz7Y"
python src/main.py --artist "Eminem"
python src/main.py --artist "Eminem" --list
```

- `--artist NAME` skips the YouTube title lookup and searches MusicBrainz directly.
- `--list` prints YouTube links without downloading.
- `-o DIR` changes the output directory (default `downloads`).

Files go to `downloads/<Artist>/<Album>/<Track>.mp3`, encoded at 320 kbps. Existing MP3s are skipped. Only album release groups are included; EPs and singles are skipped.

## Requirements

- Python 3.10+
- [FFmpeg](https://ffmpeg.org/) on `PATH`
- `pip install -r requirements.txt`
