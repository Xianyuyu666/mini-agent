from config import SKILL_DIR

# 解析 SKILL.md，返回 (name, description, body)；格式不对返回 None
def _parse_skill_file(path):
    lines = path.read_text(encoding="utf-8").splitlines()
    if not lines or lines[0].strip() != "---":
        return None

    meta = {}
    end = None
    for i in range(1,len(lines)):
        if lines[i].strip() == "---":
            end = i
            break
        if ":" in lines[i]:
            key,value = lines[i].split(":",1)
            meta[key.strip()] = value.strip()

    if end is None or "name" not in meta or "description" not in meta:
        return None

    body = "\n".join(lines[end + 1:]).strip()
    return meta["name"],meta["description"],body

# 扫描并返回技能字典
def load_skills():
    if not SKILL_DIR.exists():
        return {}
    skills = {}
    for path in SKILL_DIR.glob("*/SKILL.md"):
        result = _parse_skill_file(path)
        if result is not None:
            skills[result[0]] = {"description":result[1],"body":result[2]}
        else:
            print(f"[警告] 技能文件格式不正确，已跳过: {path}")
            continue
    return skills

# 生成调用技能说明
def build_skill_catalog(skills):
    if not skills:
        return ""
    lines = ["","可用技能（当任务匹配时，先调用 load_skill 获取完整操作说明）："]
    for name,info in skills.items():
        lines.append(f"- {name}: {info['description']}")
    return "\n".join(lines)

# 加载调用技能说明
def load_skill(name):
    skill = SKILLS.get(name)
    if skill is None:
        return f"没有名为{name} 的技能，可用技能: {'、'.join(SKILLS) or '无'}"
    return skill["body"]

# 技能字典
SKILLS = load_skills()
SYSTEM_PROMPT = "你是一个简洁、友好的中文助手。" + build_skill_catalog(SKILLS)

