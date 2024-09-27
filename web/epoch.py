from datetime import datetime, timezone
import math

def get_unix_epoch():
    return math.floor(datetime.now(timezone.utc).timestamp())