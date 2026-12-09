"""Install the unified console in the pinned EdgeZ agent checkout."""
from pathlib import Path
import shutil
import sys

source = Path(sys.argv[1]) / "accesscontrol"


def replace(path, old, new):
    file = source / path
    content = file.read_text()
    if content.count(old) != 1:
        raise ValueError(f"Unexpected agent source in {path}")
    file.write_text(content.replace(old, new))


replace("engine.go", "serveUI(w, r)\n\t\t\treturn", "http.NotFound(w, r)\n\t\t\treturn")
replace("start.go", "Handler: e.AdminHandler(),", "Handler: deviceConsole(e.AdminHandler(), consoleOrigin, true),")
replace("start.go", "listener, err := net.Listen", '''consoleOrigin, err := configuredConsoleOrigin()
	if err != nil {
		e.Close()
		return nil, err
	}
	if cert == "" || key == "" {
		e.Close()
		return nil, errors.New("ContextForge console requires TLS")
	}
	listener, err := net.Listen''')
replace("engine.go", "if subtle.ConstantTimeCompare(hash[:], e.adminHash[:]) != 1 {",
        "if r.Context().Value(consoleAdminContext{}) == nil && subtle.ConstantTimeCompare(hash[:], e.adminHash[:]) != 1 {")
replace("start.go", "SetCurrent(e)", """mcp, err := net.Listen("tcp", ":4444")
	if err != nil {
		_ = listener.Close()
		_ = e.Close()
		return nil, err
	}
	deviceAPI, err := net.Listen("tcp", "127.0.0.1:9083")
	if err != nil {
		_ = listener.Close()
		_ = mcp.Close()
		_ = e.Close()
		return nil, err
	}
	if os.Getenv("EDGEZ_CONSOLE_PUBLIC") == "true" {
		ingress, err := net.Listen("tcp", "127.0.0.1:9082")
		if err != nil {
			_ = listener.Close()
			_ = mcp.Close()
			_ = deviceAPI.Close()
			_ = e.Close()
			return nil, err
		}
		go serveConsole(ingress, deviceConsole(e.AdminHandler(), consoleOrigin, false))
	}
	go serveConsole(deviceAPI, consoleDeviceAPI(e, consoleIdentity))
	go serveFinanceTransport(mcp)
	SetCurrent(e)""")
shutil.copyfile(Path(__file__).with_name("console.go"), source / "device_console.go")
shutil.copyfile(Path(__file__).with_name("console_test.go"), source / "device_console_test.go")
