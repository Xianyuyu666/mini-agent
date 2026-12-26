from skills import build_skill_catalog,SKILLS

SYSTEM_PROMPT = "你是一个简洁、友好的中文助手。" + build_skill_catalog(SKILLS)