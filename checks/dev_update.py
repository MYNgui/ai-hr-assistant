"""Compatibility entry point for the original aihr-dev.service."""
from deploy import main


if __name__ == "__main__":
    main(dev_only=True)
