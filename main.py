from skills import SYSTEM_PROMPT
from agent import run_turn


def main():
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
    ]
    while True:
        user_input = input("\n你：").strip()

        if user_input in ("exit", "quit"):
            print("再见！")
            break

        if not user_input:
            continue

        run_turn(messages, user_input)


if __name__ == "__main__":
    main()
