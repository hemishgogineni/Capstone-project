import json
import sys
from loader import load, commands


def main(folder):
    engine = load(folder)
    for stamp, op, args in commands(folder):
        try:
            result = engine.command(stamp, op, *args)
            if result is not None:
                print(stamp, op, json.dumps(result, default=str, sort_keys=True))
        except (ValueError, KeyError) as error:
            print(stamp, op, "REJECT", error)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "data/sample")
