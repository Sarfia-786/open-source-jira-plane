"""Convert pytest's JUnit test cases into the Foundation CI report schema."""

import json
import sys
from xml.etree import ElementTree


def main(path):
    cases = ElementTree.parse(path).getroot().findall(".//testcase")
    failed = sum(
        case.find("failure") is not None or case.find("error") is not None
        for case in cases
    )
    skipped = sum(case.find("skipped") is not None for case in cases)
    print(
        json.dumps(
            {
                "total": len(cases),
                "passed": len(cases) - failed - skipped,
                "failed": failed,
                "skipped": skipped,
            }
        )
    )


if __name__ == "__main__":
    main(sys.argv[1])
