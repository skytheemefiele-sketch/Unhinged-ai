"""Workspace-scoped tools with explicit safety boundaries."""
from __future__ import annotations
import ast, re, shlex, subprocess, sys, urllib.parse, urllib.request, shutil
from pathlib import Path

class ToolError(RuntimeError): pass

class ToolBox:
    def __init__(self,workspace: str|Path,config: dict):
        self.workspace=Path(workspace).expanduser().resolve()
        self.workspace.mkdir(parents=True,exist_ok=True)
        self.config=config

    def _path(self,value: str) -> Path:
        p=(self.workspace/value).resolve()
        if p!=self.workspace and self.workspace not in p.parents: raise ToolError("Path escapes the workspace")
        return p

    def file_read(self,path: str) -> str:
        p=self._path(path)
        if not p.is_file(): raise ToolError("File does not exist")
        return p.read_text(encoding="utf-8")

    def file_write(self,path: str,content: str) -> str:
        p=self._path(path); p.parent.mkdir(parents=True,exist_ok=True)
        p.write_text(content,encoding="utf-8")
        return f"Wrote {p.relative_to(self.workspace)}"

    def file_patch(self,path: str,old: str,new: str) -> str:
        current=self.file_read(path)
        if old not in current: raise ToolError("Patch target was not found")
        return self.file_write(path,current.replace(old,new,1))

    def file_list(self,path: str=".") -> list[str]:
        p=self._path(path)
        if not p.is_dir(): raise ToolError("Directory does not exist")
        return sorted(str(x.relative_to(self.workspace))+("/" if x.is_dir() else "") for x in p.iterdir())

    def run_checks(self,kind: str="syntax",path: str=".") -> dict:
        """Run safe Python syntax checks, or the workspace unittest suite."""
        if kind=="syntax":
            target=self._path(path)
            if not target.exists(): raise ToolError("Check path does not exist")
            files=[target] if target.is_file() else sorted(target.rglob("*.py"))
            failures=[]
            checked=0
            for file in files[:500]:
                if file.suffix!=".py" or not file.is_file(): continue
                resolved=file.resolve()
                if resolved!=self.workspace and self.workspace not in resolved.parents:
                    continue
                try:
                    ast.parse(file.read_text(encoding="utf-8"),filename=str(file))
                    checked+=1
                except (SyntaxError,UnicodeError) as exc:
                    failures.append({"file":str(file.relative_to(self.workspace)),"error":str(exc)})
            return {"kind":"syntax","checked":checked,"passed":not failures,"failures":failures}
        if kind=="unittest":
            result=subprocess.run(
                [sys.executable,"-m","unittest","discover","-s","tests","-v"],
                cwd=self.workspace,capture_output=True,text=True,timeout=120
            )
            return {"kind":"unittest","returncode":result.returncode,
                    "passed":result.returncode==0,"stdout":result.stdout[-12000:],
                    "stderr":result.stderr[-12000:]}
        raise ToolError("Check kind must be 'syntax' or 'unittest'")

    def shell_exec(self,command: str,confirm: bool=False) -> dict:
        if not confirm: raise ToolError("Shell execution requires explicit confirmation")
        argv=shlex.split(command)
        if not argv: raise ToolError("Empty command")
        result=subprocess.run(argv,cwd=self.workspace,capture_output=True,text=True,timeout=120)
        return {"returncode":result.returncode,"stdout":result.stdout,"stderr":result.stderr}

    def git_checkpoint(self,message="Unhinged AI checkpoint") -> str:
        if not (self.workspace/".git").exists(): raise ToolError("Workspace is not a Git repository")
        subprocess.run(["git","add","-A"],cwd=self.workspace,check=True,capture_output=True,text=True)
        result=subprocess.run(["git","commit","-m",message],cwd=self.workspace,capture_output=True,text=True)
        if result.returncode and "nothing to commit" not in result.stdout+result.stderr:
            raise ToolError(result.stderr or result.stdout)
        return result.stdout.strip() or "No changes to checkpoint"

    def phone_intent(self,url: str) -> str:
        parsed=urllib.parse.urlparse(url)
        if parsed.scheme!="https": raise ToolError("Only HTTPS links can be opened on the phone")
        exe=shutil.which("termux-open-url")
        if not exe: raise ToolError("termux-open-url unavailable; install Termux:API")
        subprocess.run([exe,url],check=True,timeout=15)
        return "Opened link on phone"

    def web_fetch(self,url: str,max_bytes: int=1_000_000) -> str:
        parsed=urllib.parse.urlparse(url)
        if parsed.scheme!="https" or not parsed.hostname: raise ToolError("Only HTTPS URLs are accepted")
        if parsed.hostname in ("localhost","127.0.0.1","::1") or parsed.hostname.endswith(".local"):
            raise ToolError("Local network targets are blocked")
        req=urllib.request.Request(url,headers={"User-Agent":"UnhingedAI/0.1"})
        with urllib.request.urlopen(req,timeout=20) as response: data=response.read(max_bytes+1)
        if len(data)>max_bytes: raise ToolError("Response exceeded size limit")
        return data.decode("utf-8",errors="replace")

    def web_search(self,query: str) -> str:
        url="https://html.duckduckgo.com/html/?q="+urllib.parse.quote(query)
        html=self.web_fetch(url,500_000)
        html=re.sub(r"<(script|style).*?</\\1>"," ",html,flags=re.I|re.S)
        html=re.sub(r"<[^>]+>"," ",html)
        return re.sub(r"\\s+"," ",html)[:8000]
