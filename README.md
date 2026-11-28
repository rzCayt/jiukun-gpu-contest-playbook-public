# GPU 竞赛提分与协作手册

供队友开赛、交接和送评使用。先把正式规则对齐，再确保强基线、按证据换结构。

1. 看[正式赛 FAQ](docs/FAQ-正式赛速查.md)，核对 CUDA 头文件、Run 顺序和 Submit 扣次。
2. 按[队友 Playbook](PLAYBOOK.md)分题、确立强基线、排评测和收回执。用[赛制与开赛卡](docs/01-赛制与开赛卡.md)记录当场约束。
3. 直接复用[评测协调模板](prompts/05-评测协调开场.md)、[题目负责人模板](prompts/06-题目负责人派单.md)、[题目卡](templates/题目卡.md)和[评测台账](templates/评测台账.tsv)。
4. [通用 Skill](skills/contest-score-collaboration/SKILL.md)、[原版通用提示词](originals/pro/竞赛通用提示词%281%29.md)和[独立架构评审](docs/02-独立架构评审.md)供深入使用。

脚本从本机环境读取个人获准的 API 凭据。示例数据是合成算例。
