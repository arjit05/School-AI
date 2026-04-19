import sys, os, json
sys.path.insert(0, os.path.dirname(__file__))

from http.server import HTTPServer, BaseHTTPRequestHandler
from agent.society import Society

society = Society()
society.start_background_dialogue()


class Handler(BaseHTTPRequestHandler):

    def do_GET(self):
        if self.path in ("/", "/home"):
            with open("home.html", "rb") as f:
                self.send_response(200)
                self.send_header("Content-Type", "text/html")
                self.end_headers()
                self.wfile.write(f.read())

        elif self.path == "/dialogue":
            self._json(society.get_dialogue_log(limit=4))

        elif self.path == "/mastery":
            self._json(society.get_mastery())

        elif self.path == "/lesson":
            result = society.start_lesson()
            self._json(result)

        elif self.path == "/status":
            from memory.db import get_user_model, get_recent_episodes
            model  = get_user_model()
            recent = get_recent_episodes(limit=999)
            last   = get_recent_episodes(limit=1)
            self._json({
                "episodes": len(recent),
                "projects": model.get("projects", []),
                "goals":    model.get("goals", []),
                "last_topic": last[0].get("summary","") if last else "",
                "mastery": society.get_mastery(),
            })
        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self):
        if self.path == "/chat":
            length  = int(self.headers.get("Content-Length", 0))
            body    = json.loads(self.rfile.read(length))
            message = body.get("message", "").strip()

            if not message:
                self._json({"response": "Say something.", "aria": "", "orion": "", "teacher": ""})
                return
            try:
                result = society.respond(message)
                self._json({
                    "response": result["response"],
                    "aria":     result.get("aria_thought", ""),
                    "orion":    result.get("orion_thought", ""),
                    "teacher":  result.get("teacher_thought", ""),
                    "mode":     result.get("mode", "discuss"),
                })
            except Exception as e:
                self._json({"response": "Error: " + str(e), "aria": "", "orion": "", "teacher": ""})

    def _json(self, data):
        body = json.dumps(data).encode()
        self.send_response(200)
        self.send_header("Content-Type",  "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        print("[Server] " + str(args[0]) + " " + str(args[1]))


if __name__ == "__main__":
    PORT = 8000
    print("\n[Home] Aria, Orion, and Teacher ready at http://localhost:" + str(PORT) + "\n")
    HTTPServer(("localhost", PORT), Handler).serve_forever()
