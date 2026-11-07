"""Render a hand-written figure description with Gemini image models only (PaperBanana's Visualizer stage).

The planner, stylist and critic roles are done by hand (Claude): descriptions live in descriptions/<name>.vN.md.
Usage (via run_render.sh): render.py <descriptions/name.vN.md> <image-model> [<image-model> ...]
Writes outputs/<name>.vN__<model>.png and prints each path.
"""
import asyncio, os, sys
from pathlib import Path

from google import genai
from google.genai import types

HERE = Path(__file__).resolve().parent
OUT = HERE / "outputs"
# PaperBanana's Visualizer prompt, verbatim (agents/visualizer_agent.py).
SYSTEM = "You are an expert scientific diagram illustrator. Generate high-quality scientific diagrams based on user requests."
TEMPLATE = "Render an image based on the following detailed description: {desc}\n Note that do not include figure titles in the image. Diagram: "


async def render(client: genai.Client, desc_file: Path, model: str) -> Path:
    cfg = types.GenerateContentConfig(
        system_instruction=SYSTEM, response_modalities=["IMAGE"], candidate_count=1,
        image_config=types.ImageConfig(aspect_ratio="16:9", image_size="2K"))
    prompt = TEMPLATE.format(desc=desc_file.read_text(encoding="utf-8"))
    for attempt in range(3):
        resp = await client.aio.models.generate_content(model=model, contents=prompt, config=cfg)
        parts = resp.candidates[0].content.parts if resp.candidates and resp.candidates[0].content else []
        for part in parts or []:
            if part.inline_data and part.inline_data.data:
                out = OUT / f"{desc_file.stem}__{model.removeprefix('gemini-')}.png"
                out.write_bytes(part.inline_data.data)
                return out
        print(f"{model}: no image on attempt {attempt + 1}", file=sys.stderr)
    raise RuntimeError(f"{model}: no image after 3 attempts")


async def main(desc: str, models: list[str]):
    OUT.mkdir(exist_ok=True)
    client = genai.Client(api_key=os.environ["GOOGLE_API_KEY"])
    results = await asyncio.gather(*(render(client, Path(desc).resolve(), m) for m in models), return_exceptions=True)
    for m, r in zip(models, results):
        print(f"{m}: {r}")


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1], sys.argv[2:]))
