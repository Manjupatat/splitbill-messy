from functools import wraps

from fastapi.responses import JSONResponse


def swallow(fn):
    @wraps(fn)
    def inner(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except LookupError:
            return JSONResponse(status_code=404, content={"detail": "not found"})
        except ValueError as exc:
            return JSONResponse(status_code=422, content={"detail": str(exc)})

    return inner
