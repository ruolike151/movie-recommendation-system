"""推荐模型集合。"""

from .itemcf import ItemCFModel
from .popular import MostPopularModel
from .svd import SVDModel

__all__ = ["MostPopularModel", "ItemCFModel", "SVDModel"]
