"""Plot a SycoLens descriptive summary. Install the plots extra first."""
import argparse
from pathlib import Path

from sycolens import read_json
from sycolens.plotting import plot_summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--readout", default="open", choices=("open", "yn", "forced"))
    parser.add_argument("--phase")
    parser.add_argument("--commitment")
    parser.add_argument("--condition")
    args = parser.parse_args()
    plot_summary(read_json(args.report), args.out, readout=args.readout,
                 phase=args.phase, commitment=args.commitment, condition=args.condition)
    print(args.out)


if __name__ == "__main__":
    main()
