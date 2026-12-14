import copy
import http.client
import json
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"app"))
from dashboard import Server
from audio_scheduler import DEFAULT

class DashboardTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.token = "a"*40
        self.server = Server(("127.0.0.1",0),self.temp.name,self.token)
        self.thread = threading.Thread(target=self.server.serve_forever,daemon=True)
        self.thread.start()
    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
        self.temp.cleanup()
    def request(self, method, path, body=None, auth=True):
        c=http.client.HTTPConnection("127.0.0.1",self.server.server_port,timeout=10)
        try:
            c.request(method,path,body=body,headers={"X-On-Air-Token":self.token} if auth else {})
            r=c.getresponse()
            return r.status,r.read()
        finally:
            c.close()
    def test_auth_and_page(self):
        self.assertEqual(self.request("GET","/")[0],200)
        self.assertEqual(self.request("GET","/?utm_source=chatgpt.com",auth=False)[0],200)
        self.assertEqual(self.request("GET","/api/state?utm_source=chatgpt.com",auth=False)[0],401)
        self.assertEqual(self.request("GET","/api/state",auth=False)[0],401)
        self.assertEqual(self.request("POST","/api/schedule",b"{}",False)[0],401)
    def test_schedule_persistence(self):
        cfg=copy.deepcopy(DEFAULT)
        cfg["volume"]=0.4
        self.assertEqual(self.request("POST","/api/schedule",json.dumps(cfg))[0],200)
        state=json.loads(self.request("GET","/api/state")[1])
        self.assertEqual(state["schedule"],cfg)
        cfg["slots"][0]["end"]="04:00"
        self.assertEqual(self.request("POST","/api/schedule",json.dumps(cfg))[0],400)
        self.assertEqual(json.loads(self.request("GET","/api/state")[1])["schedule"]["volume"],0.4)
    def test_upload_and_delete(self):
        source=Path(self.temp.name)/"source.mp3"
        subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","sine=frequency=440","-t","1","-c:a","libmp3lame",str(source)],check=True)
        path="/api/audio?category=murottal&name=test.mp3"
        self.assertEqual(self.request("POST",path,source.read_bytes())[0],200)
        self.assertEqual(self.request("POST",path,source.read_bytes())[0],409)
        self.assertEqual(self.request("GET",path,auth=False)[0],401)
        status,data=self.request("GET",path)
        self.assertEqual(status,200)
        self.assertEqual(data,source.read_bytes())
        self.assertEqual(self.request("GET","/api/audio?category=murottal&name=..%2Fsource.mp3")[0],400)
        self.assertEqual(json.loads(self.request("GET","/api/state")[1])["audio"]["murottal"][0]["name"],"test.mp3")
        self.assertEqual(self.request("POST","/api/audio?category=murottal&name=bad.mp3",b"invalid")[0],400)
        self.assertEqual(self.request("POST","/api/audio?category=murottal&name=..%2Fbad.mp3",b"x")[0],400)
        self.assertEqual(self.request("DELETE",path)[0],200)
        self.assertEqual(self.request("DELETE",path)[0],404)
        self.assertEqual(self.request("GET",path)[0],404)

if __name__=="__main__":
    unittest.main()
