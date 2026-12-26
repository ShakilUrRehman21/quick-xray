import re


def normalize(name):
    return re.sub(r'[\W_]+', '', name.casefold())
