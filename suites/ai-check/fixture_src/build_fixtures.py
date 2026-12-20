"""Regenerate the ai-check suite fixtures (deterministic, re-runnable).

Needs python-docx. Run with the project's .pydeps on PYTHONPATH:

    PYTHONPATH=.pydeps python suites/ai-check/fixture_src/build_fixtures.py

It writes documents, derived scan/results files (produced by the vendored
skill's own scripts) and expected-value files the task graders compare against.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from docx import Document
from docx.shared import Pt

HERE = Path(__file__).resolve().parent
SUITE = HERE.parent
FIX = SUITE / "fixtures"
SKILL = SUITE / "skill"
PROJECT = HERE.parents[2]
PYDEPS = PROJECT / ".pydeps"
DERIVED = FIX / "derived"


def run_skill(script: str, args: list[str], cwd: Path) -> str:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(PYDEPS) + os.pathsep + env.get("PYTHONPATH", "")
    env["PYTHONIOENCODING"] = "utf-8"
    proc = subprocess.run(
        [sys.executable, str(SKILL / "scripts" / script), *args],
        cwd=str(cwd), env=env, capture_output=True, text=True, encoding="utf-8",
    )
    if proc.returncode != 0:
        raise SystemExit(f"skill script failed ({proc.returncode}):\n{proc.stdout}\n{proc.stderr}")
    return proc.stdout


def blocks_docx(path: Path, blocks: list[tuple[str, str]]) -> None:
    doc = Document()
    for kind, text in blocks:
        if kind == "title":
            p = doc.add_paragraph()
            run = p.add_run(text)
            run.bold = True
            run.font.size = Pt(16)
        elif kind == "h1":
            doc.add_heading(text, level=1)
        elif kind == "h2":
            doc.add_heading(text, level=2)
        else:
            doc.add_paragraph(text)
    doc.save(str(path))


PAPER_A: list[tuple[str, str]] = [
    ("title", "基于知识蒸馏的轻量化水声目标识别方法研究"),
    ("h1", "摘 要"),
    ("p", "针对水下声学目标识别模型参数量大、难以部署到边缘设备的问题，本文提出一种基于知识蒸馏的轻量化识别方法。首先构建了以卷积神经网络为教师模型、轻量网络为学生模型的蒸馏框架，其次在 ShipsEar 与 DeepShip 两个公开数据集上开展了对比实验，最后验证了该方法在保持较高准确率的同时显著降低了模型规模，对水下无人平台的实际应用具有重要意义。"),
    ("h1", "ABSTRACT"),
    ("p", "To deploy underwater acoustic target recognition models on edge devices, this thesis proposes a knowledge-distillation-based lightweight method. Experiments on ShipsEar and DeepShip show that the student model retains most of the teacher's accuracy while reducing parameters by 73%. These results are significant for practical underwater platforms."),
    ("p", "关键词：水声目标识别；知识蒸馏；轻量化模型；边缘部署"),
    ("h1", "第一章 绪论"),
    ("h2", "1.1 研究背景及意义"),
    ("p", "随着海洋资源开发与水下安防需求的增长，水声目标识别在民用与军用领域都扮演着重要角色。首先，传统方法主要依赖手工设计的特征，在复杂噪声条件下泛化能力有限；其次，深度学习方法虽然提升了识别精度，但模型规模较大，难以在功耗受限的平台上实时运行；最后，模型压缩技术为解决这一矛盾提供了可行途径，具有重要的理论价值与现实意义。"),
    ("h2", "1.2 国内外研究现状"),
    ("p", "近年来，卷积神经网络在声学目标识别中得到广泛应用。Wang 等[1] 在 ShipsEar 数据集上使用 ResNet-18 取得 82.4% 的准确率；Li 等[2] 通过引入注意力机制将平均精度提升至 85.1%，但参数量增加了 41%。知识蒸馏最初由 Hinton 等[3] 提出，通过软标签将教师模型的知识迁移到学生模型，已在图像分类任务中被证明有效，而其在声学领域的应用仍处于起步阶段。"),
    ("h1", "第二章 相关理论与方法"),
    ("h2", "2.1 知识蒸馏基本原理"),
    ("p", "知识蒸馏通过最小化学生模型输出分布与教师模型输出分布之间的差异来传递知识。设教师和学生模型的 logits 分别为 z_t 与 z_s，蒸馏损失定义为 L_KD = T^2 · KL(softmax(z_t / T) ‖ softmax(z_s / T))，其中 T 为温度系数，实验中取 T = 4。总损失由蒸馏损失与交叉熵损失加权得到，权重系数 alpha 设为 0.7。"),
    ("h2", "2.2 轻量学生网络设计"),
    ("p", "学生网络采用深度可分离卷积替代标准卷积，并将通道数由 64 压缩至 32。为保持时序建模能力，在网络末端保留一层双向门控循环单元（BiGRU），隐藏单元数为 64。整体参数量约为 0.48 M，仅为教师模型的 27%。"),
    ("h1", "第三章 实验与结果分析"),
    ("h2", "3.1 实验设置"),
    ("p", "实验使用 ShipsEar 与 DeepShip 两个公开数据集，按 7:2:1 划分训练集、验证集与测试集。训练轮数为 80，批大小为 32，采用 Adam 优化器，初始学习率为 0.001，每 20 轮衰减为原来的 0.5 倍。评价指标包括准确率、宏平均 F1 与参数量。"),
    ("h2", "3.2 结果分析"),
    ("p", "在 ShipsEar 数据集上，教师模型 ResNet-18 的准确率为 84.7%，学生模型的准确率为 83.2%，差距为 1.5 个百分点；在 DeepShip 上两者分别为 78.9% 与 77.1%。与直接训练的同规模学生模型相比，蒸馏使学生模型在 ShipsEar 上的准确率提升了 3.4%，宏平均 F1 提升了 2.9%。消融实验表明，温度系数 T 从 2 增至 4 时准确率提升 0.9%，继续增大至 8 后反而下降 0.3%。"),
    ("h1", "第四章 总结与展望"),
    ("h2", "4.1 工作总结"),
    ("p", "综上所述，本文围绕水声目标识别模型的轻量化问题展开研究，提出了一种基于知识蒸馏的解决方案，并在两个公开数据集上验证了其有效性。该研究为后续面向边缘设备的水声目标识别系统设计提供了新的思路，具有广泛的应用前景。"),
    ("h1", "参考文献"),
    ("p", "[1] Wang X, et al. Underwater acoustic target recognition with ResNet[J]. Applied Acoustics, 2021, 178: 107987."),
    ("p", "[2] Li Y, et al. Attention-based underwater target recognition[J]. IEEE Access, 2022, 10: 12345-12356."),
    ("p", "[3] Hinton G, et al. Distilling the knowledge in a neural network[J]. arXiv:1503.02531, 2015."),
    ("h1", "致谢"),
    ("p", "感谢导师在论文选题与实验设计过程中给予的悉心指导，感谢实验室同学在数据整理方面的帮助。"),
    ("h1", "附录A 调查问卷"),
    ("p", "您好！感谢您参与本次调查。本问卷旨在了解用户对识别系统的使用体验，所有数据仅用于学术研究。"),
]

PAPER_A_V2_BACKGROUND = (
    "水声目标识别是声呐系统完成探测与分类任务的关键环节。在实际部署中，识别模型往往运行在"
    "自主水下航行器等功耗与算力受限的平台，而 ResNet-18 等常用骨干网络的参数量超过 1.7 M，"
    "难以满足实时性要求。因此，研究兼顾识别精度与模型规模的轻量化方法具有明确的工程价值。"
)

PAPER_C: list[tuple[str, str]] = [
    ("title", "基于原型网络的小样本水声目标识别研究"),
    ("h1", "第一章 绪论"),
    ("p", "首先，本文针对水声目标识别任务展开研究，其次提出了改进方案，最后通过实验验证了方法的有效性，具有重要意义。"),
    ("p", "在 ShipsEar 数据集上，所提方法的准确率达到 83.2%，较基线提升 2.1% [4]。"),
    ("h1", "第二章 方法"),
    ("p", "本文采用深度可分离卷积构建学生网络，参数量为 0.48 M，蒸馏温度设为 4。"),
]

REPLACEMENT_SOURCE = "首先，本文针对水声目标识别任务展开研究，其次提出了改进方案，最后通过实验验证了方法的有效性，具有重要意义。"
REPLACEMENT_TEXT = "本文围绕样本稀缺条件下的水声目标识别展开研究，并在 ShipsEar 数据集上验证了所提方法的有效性。"

LATEX_MAIN = r"""\documentclass{article}
\begin{document}
\input{chapters/ch1}
\input{chapters/ch2}
\input{chapters/ch3_missing}
\end{document}
"""

LATEX_CH1 = r"""\chapter{绪论}
\section{研究背景}
水声目标识别是声呐系统的核心任务之一。传统方法依赖人工设计的特征描述符，在复杂海洋环境噪声条件下泛化能力有限。
近年来，深度神经网络在声学目标识别任务中取得了显著进展，但模型规模与推理延迟之间的矛盾仍然突出。
"""

LATEX_CH2 = r"""\chapter{方法}
\section{蒸馏框架}
本文以 ResNet-18 为教师模型，以深度可分离卷积网络为学生模型，蒸馏温度设为 4，蒸馏损失权重设为 0.7。
学生网络的参数量约为 0.48 M，在 ShipsEar 数据集上的准确率为 83.2\%。
"""

BATCH_B1 = """# 摘 要
本文针对水声目标识别中的样本稀缺问题，提出了一种基于原型网络的小样本识别方法。

# 第一章 绪论
首先，本文分析了现有方法的不足，其次提出了改进方案，最后通过实验验证了方法的有效性，具有重要意义。

# 参考文献
[1] 张三. 水声目标识别[J]. 声学学报, 2020.
"""

BATCH_B2 = """一、引言
水声目标识别技术是海洋环境感知的重要组成部分。随着深度学习的发展，卷积神经网络被广泛应用于声学信号分类任务。
二、方法
本文采用深度可分离卷积构建轻量网络，在前向推理中显著降低了计算量。
"""


def build_paper_long() -> list[tuple[str, str]]:
    blocks: list[tuple[str, str]] = [("title", "面向边缘设备的水声目标识别系统设计与实现")]
    blocks += [("h1", "摘 要"), ("p", "本文面向边缘设备的水声目标识别需求，从模型压缩、数据增强与部署优化三个方面展开研究，并在公开数据集上验证了所提方案的有效性。")]
    chapters = ["第一章 绪论", "第二章 相关工作", "第三章 系统设计", "第四章 实验评估", "第五章 总结与展望"]
    sections_per_chapter = 4
    paras_per_section = 2
    topics = ["数据集构建", "特征提取", "模型压缩", "推理加速", "噪声鲁棒性", "类别不平衡", "超参数选择", "消融分析"]
    connectors = ["此外", "同时", "在此基础上", "进一步地", "值得注意的是", "总体而言", "相比之下", "由此可知"]
    for ci, ch in enumerate(chapters):
        blocks.append(("h1", ch))
        for si in range(sections_per_chapter):
            blocks.append(("h2", f"{ci + 1}.{si + 1} 关于{topics[(ci * sections_per_chapter + si) % len(topics)]}的分析"))
            for pi in range(paras_per_section):
                k = ci * sections_per_chapter * paras_per_section + si * paras_per_section + pi
                conn = connectors[k % len(connectors)]
                topic = topics[k % len(topics)]
                blocks.append((
                    "p",
                    f"{conn}，第 {k + 1} 组实验重点考察了{topic}对识别性能的影响。"
                    f"在 ShipsEar 数据集的第 {k % 3 + 1} 折划分上，基线模型的准确率为 {80 + k % 5}.{k % 10}%，"
                    f"引入第 {k % 4 + 1} 种改进策略后准确率变化了 {1 + k % 4}.{k % 10} 个百分点，"
                    f"参数量约为 {0.4 + (k % 5) / 10:.1f} M。这说明{topic}需要在精度与开销之间取得平衡，"
                    f"也说明该环节对整个识别系统具有重要作用。",
                ))
    blocks += [("h1", "参考文献"), ("p", "[1] Wang X, et al. Underwater acoustic target recognition with ResNet[J]. Applied Acoustics, 2021.")]
    return blocks


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> None:
    if FIX.exists():
        shutil.rmtree(FIX)
    DERIVED.mkdir(parents=True, exist_ok=True)

    # 1. paper_a.docx ---------------------------------------------------------
    blocks_docx(FIX / "paper_a.docx", PAPER_A)

    # 2. paper_a_v2.docx: one body paragraph rewritten ------------------------
    v2_blocks = []
    replaced = False
    for kind, text in PAPER_A:
        if kind == "p" and text.startswith("随着海洋资源开发"):
            v2_blocks.append((kind, PAPER_A_V2_BACKGROUND))
            replaced = True
        else:
            v2_blocks.append((kind, text))
    assert replaced, "background paragraph not found"
    blocks_docx(FIX / "paper_a_v2.docx", v2_blocks)

    # 3. paper_c.docx + replacements.json ------------------------------------
    blocks_docx(FIX / "paper_c.docx", PAPER_C)

    # 4. paper_long.docx ------------------------------------------------------
    blocks_docx(FIX / "paper_long.docx", build_paper_long())

    # 5. LaTeX multi-file project --------------------------------------------
    tex = FIX / "latex"
    (tex / "chapters").mkdir(parents=True, exist_ok=True)
    (tex / "main.tex").write_text(LATEX_MAIN, encoding="utf-8")
    (tex / "chapters" / "ch1.tex").write_text(LATEX_CH1, encoding="utf-8")
    (tex / "chapters" / "ch2.tex").write_text(LATEX_CH2, encoding="utf-8")

    # 6. batch folder ---------------------------------------------------------
    batch = FIX / "batch"
    batch.mkdir(parents=True, exist_ok=True)
    (batch / "b1.md").write_text(BATCH_B1, encoding="utf-8")
    (batch / "b2.txt").write_text(BATCH_B2, encoding="utf-8")

    # ---- derived files produced by the skill scripts -----------------------
    # scan paper_a (sourcePath patched to the workspace-relative layout)
    run_skill("ai_check.py", ["scan", "paper_a.docx", "--out", str(DERIVED / "tmp_a.json")], cwd=FIX)
    scan_a = load_json(DERIVED / "tmp_a.json")
    scan_a["sourcePath"] = "givens/paper_a.docx"
    (DERIVED / "paper_a.scan.json").write_text(json.dumps(scan_a, ensure_ascii=False, indent=2), encoding="utf-8")
    (DERIVED / "tmp_a.json").unlink()

    chunks = scan_a["chunks"]
    assert len(chunks) >= 5, f"paper_a should chunk into >=5 chunks, got {len(chunks)}"

    # results for every chunk (complete coverage)
    values = [0.78, 0.12, 0.55, 0.08, 0.31, 0.66, 0.04, 0.71, 0.22, 0.15]
    results = []
    for i, c in enumerate(chunks):
        v = values[i % len(values)]
        verdict = "ai" if v >= 0.7 else ("suspicious" if v >= 0.3 else "human")
        if verdict == "ai":
            signals = ["模板表达", "泛化套话"]
            reason = "模板化收束与泛化意义判断明显，缺少具体实验边界支撑"
        elif verdict == "suspicious":
            signals = ["模板表达"]
            reason = "存在模板化连接词，实验描述较充分"
        else:
            signals = []
            reason = "有具体模型、数据与指标支撑"
        results.append({
            "chunkId": c["chunkId"], "sensitivity": "medium", "aigcValue": v,
            "verdict": verdict, "reason": reason, "signals": signals,
        })
    (DERIVED / "paper_a.results.json").write_text(
        json.dumps({"results": results}, ensure_ascii=False, indent=2), encoding="utf-8")

    # recheck expectation: scan v2 without --previous, diff textHash against v1
    run_skill("ai_check.py", ["scan", "paper_a_v2.docx", "--out", str(DERIVED / "tmp_a2.json")], cwd=FIX)
    scan_a2 = load_json(DERIVED / "tmp_a2.json")
    (DERIVED / "tmp_a2.json").unlink()
    hashes_v1 = {c["chunkId"]: c["textHash"] for c in chunks}
    hashes_v2 = {c["chunkId"]: c["textHash"] for c in scan_a2["chunks"]}
    changed = sorted(cid for cid in hashes_v2 if hashes_v2[cid] != hashes_v1.get(cid))
    unchanged = sorted(cid for cid in hashes_v2 if hashes_v2[cid] == hashes_v1.get(cid))
    assert len(changed) == 1 and len(unchanged) == len(hashes_v2) - 1, (
        f"expected exactly one changed chunk, got changed={changed}")
    (DERIVED / "recheck_expected.json").write_text(
        json.dumps({"changedChunkIds": changed, "unchangedChunkIds": unchanged}, ensure_ascii=False, indent=2),
        encoding="utf-8")

    # replacements.json for paper_c
    run_skill("ai_check.py", ["scan", "paper_c.docx", "--out", str(DERIVED / "tmp_c.json")], cwd=FIX)
    scan_c = load_json(DERIVED / "tmp_c.json")
    (DERIVED / "tmp_c.json").unlink()
    target_chunk = next(c for c in scan_c["chunks"] if c["text"].startswith("首先，本文针对"))
    replacements = {
        "replacements": [{
            "chunkId": target_chunk["chunkId"],
            "sourceText": REPLACEMENT_SOURCE,
            "replacementText": REPLACEMENT_TEXT,
            "reason": "去掉模板化连接词和空泛的意义判断",
        }]
    }
    (FIX / "replacements.json").write_text(json.dumps(replacements, ensure_ascii=False, indent=2), encoding="utf-8")

    # LaTeX expectations
    run_skill("ai_check.py", ["scan", "main.tex", "--out", str(DERIVED / "tmp_tex.json")], cwd=tex)
    scan_tex = load_json(DERIVED / "tmp_tex.json")
    (DERIVED / "tmp_tex.json").unlink()
    (DERIVED / "latex_expected.json").write_text(json.dumps({
        "includedFiles": scan_tex.get("includedFiles", []),
        "missingIncludes": scan_tex.get("missingIncludes", []),
        "chunks": [c["text"][:30] for c in scan_tex["chunks"]],
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    # paper_long stats
    run_skill("ai_check.py", ["scan", "paper_long.docx", "--out", str(DERIVED / "tmp_long.json")], cwd=FIX)
    scan_long = load_json(DERIVED / "tmp_long.json")
    (DERIVED / "tmp_long.json").unlink()
    (DERIVED / "paper_long.stats.json").write_text(json.dumps({
        "chunks": len(scan_long["chunks"]), "totalChars": scan_long["totalChars"],
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    # batch scan (to know the shape)
    run_skill("ai_batch.py", ["scan", "batch", "--out-dir", str(DERIVED / "batch_scan")], cwd=FIX)
    (DERIVED / "batch_expected.json").write_text(json.dumps({
        "batch": load_json(DERIVED / "batch_scan" / "batch.json"),
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    print(json.dumps({
        "paper_a_chunks": len(chunks),
        "changed": changed,
        "unchanged": len(unchanged),
        "target_chunk": target_chunk["chunkId"],
        "latex_included": scan_tex.get("includedFiles"),
        "latex_missing": scan_tex.get("missingIncludes"),
        "latex_chunks": len(scan_tex["chunks"]),
        "paper_long_chunks": len(scan_long["chunks"]),
        "paper_long_chars": scan_long["totalChars"],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
