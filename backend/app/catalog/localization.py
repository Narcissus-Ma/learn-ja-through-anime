def resolve(value, locale):
    if not isinstance(value, dict):
        return value
    for key in (locale, "zh-CN"):
        if value.get(key) is not None:
            return value[key]
    for item in value.values():
        if isinstance(item, list) or item or item == 0:
            return item
    return None
