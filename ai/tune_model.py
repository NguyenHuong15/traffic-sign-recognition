"""Fine-tune the first checkpoint with the second augmentation profile."""

import sys
from .train import main

if __name__ == "__main__":
    sys.argv[1:1] = ["--profile", "tuned", "--name", "vnts-tuned", "--model", "ai/runs/vnts-baseline/weights/best.pt"]
    main()
