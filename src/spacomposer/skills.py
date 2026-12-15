"""Skill 包：渐进式披露的领域知识层（Anthropic Agent Skills 模式的轻量实现）。

Skills 记录领域知识、推荐流程、常见错误和输出检查。Work 根据任务单中的
Skill ID 加载正文。``requires_toolsets`` 是兼容旧文档的元数据。

新增 skill = 在 skills/ 下建一个目录、放一个 SKILL.md，无需改任何代码。

SKILL.md 格式（兼容 Anthropic Agent Skills 规范的最小子集）：

    ---
    name: scrna_basic
    description: 单细胞转录组基础分析（QC→归一化→聚类→marker）
    when_to_use: 输入是表达矩阵（10x h5/h5ad），任务是标准 scRNA-seq 流程
    requires_toolsets: [scanpy_basic]
    ---

    （正文：流程、阈值经验、常见坑、输出契约……）

frontmatter 只支持 ``key: value`` 和 ``key: [a, b]`` 两种写法（不引 pyyaml）。
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

_DEFAULT_SKILLS_DIR = Path(__file__).resolve().parent / "data" / "skills"

_FRONTMATTER = re.compile(r"\A---[ \t]*\n(.*?)\n---[ \t]*\n?", re.DOTALL)


@dataclass(frozen=True)
class SkillSpec:
    """一个可按需读取的 skill。正文在 load 时已读入，目录构建零 IO 开销。"""

    name: str
    description: str
    when_to_use: str
    requires_toolsets: tuple[str, ...]
    body: str  # frontmatter 之后的正文（写给 LLM 的上岗培训）
    path: Path  # SKILL.md 路径（审计/调试）


def parse_skill_md(text: str, path: Path) -> SkillSpec:
    """解析一个 SKILL.md。缺 frontmatter 关键字段时抛 ValueError。"""
    meta: dict[str, object] = {}
    body = text
    match = _FRONTMATTER.match(text)
    if match:
        for line in match.group(1).splitlines():
            line = line.strip()
            if not line or line.startswith("#") or ":" not in line:
                continue
            key, _, value = line.partition(":")
            key, value = key.strip(), value.strip()
            if value.startswith("[") and value.endswith("]"):
                meta[key] = tuple(v.strip() for v in value[1:-1].split(",") if v.strip())
            else:
                meta[key] = value
        body = text[match.end():].strip()
    name = str(meta.get("name") or path.parent.name)
    description = str(meta.get("description") or "")
    if not description:
        raise ValueError(f"{path}: frontmatter 缺少 description")
    requires = meta.get("requires_toolsets") or ()
    if isinstance(requires, str):  # 容错：写成单个字符串而非列表
        requires = (requires,)
    return SkillSpec(
        name=name,
        description=description,
        when_to_use=str(meta.get("when_to_use") or ""),
        requires_toolsets=tuple(requires),
        body=body,
        path=path,
    )


def load_skills(skills_dir: str | Path | None = None) -> dict[str, SkillSpec]:
    """扫描 skills_dir 下所有 */SKILL.md。目录不存在返回空表；坏文件跳过。

    同名 skill 后出现者覆盖先出现者（按目录名排序，行为确定）。
    """
    root = Path(skills_dir) if skills_dir else _DEFAULT_SKILLS_DIR
    catalog: dict[str, SkillSpec] = {}
    if not root.is_dir():
        return catalog
    for path in sorted(root.glob("*/SKILL.md")):
        try:
            spec = parse_skill_md(path.read_text(encoding="utf-8"), path)
        except (ValueError, OSError):
            continue  # 坏 skill 不应拖垮整个系统
        catalog[spec.name] = spec
    return catalog


def render_skill_catalog(catalog: dict[str, SkillSpec]) -> str:
    """渲染 Level-1 目录为 prompt 文本（只含元信息）。"""
    if not catalog:
        return "(No skills available.)"
    lines = []
    for spec in catalog.values():
        line = f"- `{spec.name}`: {spec.description}"
        if spec.when_to_use:
            line += f" | Use when: {spec.when_to_use}"
        lines.append(line)
    return "\n".join(lines)
