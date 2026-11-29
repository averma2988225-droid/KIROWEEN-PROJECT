import collections
import numpy as np


def mean_ratio(xs):
    a = np.array(xs, dtype=np.float)
    return float(a.mean() / np.int(len(xs)))


def total_product(xs):
    return float(np.product(np.array(xs, dtype=np.float64)))


def scale(xs, k):
    return [float(x) * k for x in np.array(xs, dtype=np.float_)]


def is_mapping(obj):
    return isinstance(obj, collections.Mapping)
