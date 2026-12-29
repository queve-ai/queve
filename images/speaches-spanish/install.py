"""Puts kokoro_spanish.py and spanish_figures.py in the image of Speaches, in its build (Dockerfile): beside kokoro-onnx, and called
where Speaches called it. The build fails if what it replaces or what it leans on is not what was read (their sums: another version of
Speaches or of kokoro-onnx has to be looked at), or if what it says is not Spanish.

    python install.py <the folder of this file>        with the Python of Speaches"""

from __future__ import annotations

import asyncio
import hashlib
import importlib.metadata
import shutil
import sys
from pathlib import Path

KOKORO = "0.4.5"
SUMS = {
    "speaches/executors/kokoro/utils.py": "1e1ed5073c693bb293da8120847516b36f83d2f10a03847cda86f68a4f057c3b",
    "speaches/routers/speech.py": "d64301c4323ec0060e0c0b15d37ea0c82fedd5b92eaa80234f8fb02bcfa3beaa",
    "kokoro_onnx/__init__.py": "1655f5b21da61769cd26eef5bd3be24c0cb617baf629094b655cab5c6acd19ba",
    "kokoro_onnx/config.py": "e7e80b404564b95ebf82d22ac43f7c51fe124f165986ed736e6d5df2f2881942",
    "kokoro_onnx/tokenizer.py": "3b0c4873a24c5dadbac37e0dae420917b4899fa899149418d8184d0b1749a0a7",
    "kokoro_onnx/trim.py": "9f722b78896becca5ae7b1a5f955ed8750a03a03c0c1712e9e8407c2d7bd9eae",
}
# In each file of Speaches, what is there once and what goes in its place.
CHANGES = {
    "speaches/executors/kokoro/utils.py": {
        "from kokoro_onnx import Kokoro\n": "from kokoro_onnx import Kokoro\nimport kokoro_spanish\n",
        "kokoro_tts.create_stream(text, voice, lang=voice_language, speed=speed)":
            "kokoro_spanish.create_stream(kokoro_tts, text, voice, lang=voice_language, speed=speed)",
    },
    "speaches/routers/speech.py": {
        "from fastapi import APIRouter, HTTPException, Response\n":
            "from fastapi import APIRouter, HTTPException, Response\nimport kokoro_spanish\n",
        """                sample_rate=body.sample_rate,
            )
            # these file formats""": """                sample_rate=body.sample_rate,
            )
            audio_generator = await kokoro_spanish.begun(audio_generator)
            # these file formats""",
    },
}


def main(source: Path) -> None:
    import kokoro_onnx
    import speaches

    # Their folders: speaches is one without __init__.py.
    folders = {"kokoro_onnx": Path(kokoro_onnx.__file__).parent, "speaches": Path(next(iter(speaches.__path__)))}
    if (version := importlib.metadata.version("kokoro-onnx")) != KOKORO:
        sys.exit(f"kokoro-onnx is {version}, not {KOKORO}")
    paths = {name: folders[name.split("/")[0]].joinpath(*name.split("/")[1:]) for name in SUMS}
    for name, expected in SUMS.items():
        if hashlib.sha256(paths[name].read_bytes()).hexdigest() != expected:
            sys.exit(f"{paths[name]} is not the one that kokoro_spanish.py was written for")
    for name in ("kokoro_spanish.py", "spanish_figures.py"):
        shutil.copyfile(source / name, folders["kokoro_onnx"].parent / name)
    for name, changes in CHANGES.items():
        code = paths[name].read_text(encoding="utf-8")
        for before, after in changes.items():
            if code.count(before) != 1:
                sys.exit(f"{paths[name]} does not have once: {before.strip()}")
            code = code.replace(before, after)
        paths[name].write_text(code, encoding="utf-8")
    check()


def check() -> None:
    """The phonemes, with the espeak-ng of the image, and what a failure does."""
    import kokoro_spanish
    from kokoro_onnx.config import VOCAB
    from kokoro_onnx.tokenizer import Tokenizer
    from speaches.executors.kokoro import utils
    from speaches.routers import speech

    Tokenizer()         # it says where espeak-ng is
    for text, expected in {
        "El trabajo de junio.": "el tɾaβˈaxo ðe xˈunjo.",
        "El perro rojo.": "el pˈero rˈoxo.",
        "La IA de la UPM, por ejemplo.": "la ˌiˈaː ðe la u pˈe ˈeme, poɾ exˈemplo.",
        "Paga el IVA.": "pˈaɣa el ˈiβa.",
        "Es MUY importante: NO se admite.": "ˈes mˈuj ˌimpoɾtˈante: nˈo se admˈite.",
        "LA UPM DA UN MES.": "la u pˈe ˈeme ðˈa ˈun mˈes.",
        "Son 1.234 euros, el 15/10/2026.":
            "sˈon mˈil ðosθjˈentos tɾˌeɪntaikwˈatɾo ˈeʊɾos, el kˈinθe ðe oktˈuβɾe ðe ðˈos mˈil βeɪntisˈeɪs.",
    }.items():
        if (said := kokoro_spanish.spoken(text)) != [expected]:
            sys.exit(f"{text!r} is said {said}, not {expected!r}")
    lost = {c for sounds in kokoro_spanish.SOUNDS.values() for c in sounds if c not in VOCAB}
    if lost or utils.kokoro_spanish is not kokoro_spanish:
        sys.exit(f"without its symbols in Kokoro: {lost}")
    asyncio.run(fails(speech, utils))


async def fails(speech, utils) -> None:
    """A batch that fails, the first or a later one, is an error of the route of Speaches and not a wait without end."""
    from kokoro_onnx import Kokoro
    from kokoro_onnx.tokenizer import Tokenizer
    from numpy import full, float32

    class Broken(Kokoro):
        def __init__(self, good: int):
            self.tokenizer, self.good = Tokenizer(), good

        def get_voice_style(self, name):
            return None

        def _create_audio(self, phonemes, voice, speed):
            self.good -= 1
            if self.good < 0:
                raise MemoryError("a test")
            return full(24000, 0.5, float32), 24000

    for voice in ("ef_dora", "af_heart"):
        for good in (0, 1):
            pieces = 0
            try:
                async with asyncio.timeout(20):
                    stream = utils.generate_audio(Broken(good), "one two three four five. " * 60, voice)
                    async for _ in await speech.kokoro_spanish.begun(stream):
                        pieces += 1
                sys.exit(f"{voice}: a speech that fails after {good} batches ends as if it were whole")
            except MemoryError:
                if pieces != good:
                    sys.exit(f"{voice}: {pieces} pieces before the failure, not {good}")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
