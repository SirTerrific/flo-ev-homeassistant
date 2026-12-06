"""Constants for the FLO EV Charging integration."""
from datetime import timedelta

DOMAIN = "flo_ev"
CONF_REFRESH_TOKEN = "refresh_token"
SCAN_INTERVAL = timedelta(seconds=60)

# Values taken from the FLO Android app 3.8.70 (Canada production region).
AUTH_URL = "https://auth.pingone.ca/6cedc65f-98e2-4651-bdb8-88ee4936c9ba/"
CLIENT_ID = "a52eedc6-7bcc-4d35-a57a-ef2685bd8101"
API_URL = "https://emobility.flo.ca/"
SCOPE = "eMobility:all"
