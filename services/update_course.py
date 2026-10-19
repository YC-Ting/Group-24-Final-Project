import requests
from pathlib import Path
import json

BASE_DIR = Path(__file__).parent.parent
COURSE_FILE = BASE_DIR / "data" / "courses.json"
REQUEST_DATA = BASE_DIR / "data" / "reqest_data.json"

COURSE_DATA_PATH = "https://www.ccxp.nthu.edu.tw/ccxp/INQUIRE/JH/OPENDATA/open_course_data.json"

requests.packages.urllib3.disable_warnings(
    requests.packages.urllib3.exceptions.InsecureRequestWarning
)

data = requests.get(COURSE_DATA_PATH, verify = False) # with vertify, requests will throw SSLCertVerificationError, maybe find a way to get the SSL vertify

status_code = data.status_code

if status_code == 200:
    with open(REQUEST_DATA, mode="r+") as request_data:
        read_data = json.load(request_data)
        if(read_data["Update_course"]["Last-Modified"] != data.headers["Last-Modified"]):
            read_data["Update_course"]["Last-Modified"] = data.headers["Last-Modified"] # modify last request
            request_data.seek(0)
            json.dump(read_data, request_data) # rewrite file
            with open(COURSE_FILE, mode="w+") as f: # write latest course data
                f.write(data.text)
