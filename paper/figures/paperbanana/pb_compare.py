"""Two-stage PaperBanana run: one Argon description per figure, rendered by several image models.

plan:   run_pb.sh plan   <name> <content.md> <caption>             -> outputs/<name>.desc.md (review/edit it)
render: run_pb.sh render <name> <image-model> [<image-model> ...]  -> outputs/<name>__<model>__r<k>.jpg
Runs with PaperBanana's venv from ./PaperBanana (commit in PAPERBANANA_COMMIT, plus paperbanana-nano-banana.patch).
"""
import asyncio, base64, copy, json, os, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PB = HERE / "PaperBanana"; sys.path.insert(0, str(PB)); os.chdir(PB)
OUT = HERE / "outputs"; OUT.mkdir(exist_ok=True)
MAIN = "gemini-4-argon"
ROUNDS = 2
TASK = "diagram"

from utils import config  # noqa: E402
from utils.paperviz_processor import PaperVizProcessor  # noqa: E402
from agents.planner_agent import PlannerAgent  # noqa: E402
from agents.visualizer_agent import VisualizerAgent  # noqa: E402
from agents.stylist_agent import StylistAgent  # noqa: E402
from agents.critic_agent import CriticAgent  # noqa: E402
from agents.retriever_agent import RetrieverAgent  # noqa: E402
from agents.vanilla_agent import VanillaAgent  # noqa: E402
from agents.polish_agent import PolishAgent  # noqa: E402
from utils.legacy_generation_options import generation_additional_info  # noqa: E402


def exp(image_model: str):
    return config.ExpConfig(dataset_name="Demo", split_name="demo", exp_mode="demo_full", retrieval_setting="auto",
                            main_model_name=MAIN, image_gen_model_name=image_model, work_dir=PB)


async def plan(name: str, content_file: str, caption: str):
    cfg = exp("gemini-3-pro-image")
    data = {"filename": name, "caption": caption, "visual_intent": caption,
            "content": Path(content_file).read_text(encoding="utf-8"),
            "additional_info": generation_additional_info("16:9", None), "max_critic_rounds": ROUNDS}
    data = await RetrieverAgent(exp_config=cfg).process(data, retrieval_setting="auto")
    data = await PlannerAgent(exp_config=cfg).process(data)
    data = await StylistAgent(exp_config=cfg).process(data)
    desc = str(data.get(f"target_{TASK}_stylist_desc0", ""))
    if len(desc) < 200:  # PaperBanana stores "Error" when every model call failed
        sys.exit(f"plan failed for {name}: stylist description is {desc!r}")
    (OUT / f"{name}.plan.json").write_text(json.dumps(data, ensure_ascii=False, indent=1, default=str))
    (OUT / f"{name}.desc.md").write_text(data[f"target_{TASK}_stylist_desc0"], encoding="utf-8")
    print(OUT / f"{name}.desc.md")


async def render_one(name: str, data: dict, image_model: str):
    cfg = exp(image_model)
    proc = PaperVizProcessor(exp_config=cfg, vanilla_agent=VanillaAgent(exp_config=cfg),
                             planner_agent=PlannerAgent(exp_config=cfg), visualizer_agent=VisualizerAgent(exp_config=cfg),
                             stylist_agent=StylistAgent(exp_config=cfg), critic_agent=CriticAgent(exp_config=cfg),
                             retriever_agent=RetrieverAgent(exp_config=cfg), polish_agent=PolishAgent(exp_config=cfg))
    data = copy.deepcopy(data)
    data.pop(f"target_{TASK}_desc0", None)  # render only the stylist description, the one we reviewed
    data = await proc.visualizer_agent.process(data)
    data = await proc._run_critic_iterations(data, TASK, max_rounds=ROUNDS, source="stylist")
    keys = [f"target_{TASK}_stylist_desc0_base64_jpg"] + [f"target_{TASK}_critic_desc{i}_base64_jpg" for i in range(ROUNDS)]
    tag = image_model.replace("gemini-", "")
    for i, k in enumerate(keys):
        if data.get(k):
            p = OUT / f"{name}__{tag}__r{i}.jpg"
            p.write_bytes(base64.b64decode(data[k]))
            print(p)
    for i in range(ROUNDS):
        s = data.get(f"target_{TASK}_critic_suggestions{i}")
        if s:
            (OUT / f"{name}__{tag}__critic{i}.md").write_text(str(s), encoding="utf-8")


async def render(name: str, models: list[str]):
    data = json.loads((OUT / f"{name}.plan.json").read_text())
    reviewed = OUT / f"{name}.desc.md"
    data[f"target_{TASK}_stylist_desc0"] = reviewed.read_text(encoding="utf-8")  # picks up my edits
    await asyncio.gather(*(render_one(name, data, m) for m in models))


if __name__ == "__main__":
    stage, name, *rest = sys.argv[1:]
    asyncio.run(plan(name, rest[0], rest[1]) if stage == "plan" else render(name, rest))
