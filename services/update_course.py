import json
import requests
import time

from pathlib import Path

BASE_DIR = Path(__file__).parent.parent
COURSE_FILE = BASE_DIR / "data" / "courses.json"
REQUEST_DATA = BASE_DIR / "data" / "reqest_data.json"
COURSE_DATA_PATH = "https://www.ccxp.nthu.edu.tw/ccxp/INQUIRE/JH/OPENDATA/open_course_data.json"

requests.packages.urllib3.disable_warnings(
    requests.packages.urllib3.exceptions.InsecureRequestWarning
)

def update():
    """update course data when update, return true when update success"""
    last_request_time = int(time.time())
    request_data = open(REQUEST_DATA, mode="r+")
    read_data = json.load(request_data)

    if last_request_time - read_data["Update_course"]["last_request_time"] >= 86400:
        read_data["Update_course"]["last_request_time"] = last_request_time - last_request_time % 86400
        data = requests.get(COURSE_DATA_PATH, verify = False) # if vertify, requests will throw SSLCertVerificationError, maybe find a way to get the SSL vertify
        status_code = data.status_code

        if status_code == 200:
            if(read_data["Update_course"]["Last-Modified"] != data.headers["Last-Modified"]):
                read_data["Update_course"]["Last-Modified"] = data.headers["Last-Modified"] # modify last request
                with open(COURSE_FILE, mode="w") as f: # write latest course data
                    f.write(data.text)

                request_data.seek(0)
                json.dump(read_data, request_data) # rewrite file only if request success and course data modified
                request_data.truncate()
                request_data.close()
                return True
    request_data.close()
    return False
