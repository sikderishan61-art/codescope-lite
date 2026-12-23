import json

import app.services.billing
from app import utils

print(json.dumps(utils.slug("x")), app.services.billing.bill)
