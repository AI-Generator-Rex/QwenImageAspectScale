# __init__.py

from .QwenImageAspectScale import QwenImageAspectScale, MULTIPLE

NODE_CLASS_MAPPINGS = {
    "QwenImageAspectScale": QwenImageAspectScale,
}

__all__ = ["NODE_CLASS_MAPPINGS"]
