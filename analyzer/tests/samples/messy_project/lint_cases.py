"""Code that Ruff should flag."""


def risky(value, bucket=[]):
    try:
        bucket.append(eval(value))
    except:
        pass
    return bucket
