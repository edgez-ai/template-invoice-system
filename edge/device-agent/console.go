package accesscontrol

import (
	"errors"
	"net"
	"net/http"
	"net/http/httputil"
	"net/url"
	"os"
	"strings"
	"time"
)

const consolePrefix = "/contextforge"
const uiUpstream = "http://127.0.0.1:3000"

func configuredConsoleOrigin() (*url.URL, error) {
	origin, err := url.Parse(os.Getenv("EDGEZ_CONSOLE_ORIGIN"))
	if err != nil || origin.Scheme != "https" || origin.Hostname() == "" || origin.User != nil ||
		origin.Path != "" || origin.RawQuery != "" || origin.Fragment != "" {
		return nil, errors.New("EDGEZ_CONSOLE_ORIGIN must be the exact HTTPS management origin")
	}
	return origin, nil
}

func deviceConsole(admin http.Handler, origin *url.URL) http.Handler {
	target, _ := url.Parse(uiUpstream)
	proxy := httputil.ReverseProxy{
		Rewrite: func(request *httputil.ProxyRequest) {
			request.SetURL(target)
			request.Out.Host = origin.Host
			request.Out.Header.Del("Authorization")
		},
		ModifyResponse: func(response *http.Response) error {
			if location := response.Header.Get("Location"); strings.HasPrefix(location, "/") &&
				!strings.HasPrefix(location, "//") && !strings.HasPrefix(location, consolePrefix+"/") {
				response.Header.Set("Location", consolePrefix+location)
			}
			cookies := response.Header.Values("Set-Cookie")
			response.Header.Del("Set-Cookie")
			for _, cookie := range cookies {
				parts := strings.Split(cookie, ";")
				for i, part := range parts[1:] {
					if strings.EqualFold(strings.TrimSpace(part), "path=/") {
						parts[i+1] = " Path=" + consolePrefix + "/"
					}
				}
				response.Header.Add("Set-Cookie", strings.Join(parts, ";"))
			}
			return nil
		},
	}
	ui := http.StripPrefix(consolePrefix, &proxy)
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if !localManagementPeer(r.RemoteAddr) {
			http.Error(w, "LAN source required", http.StatusForbidden)
			return
		}
		if strings.HasPrefix(r.URL.Path, "/api/") {
			// Existing token-authenticated local CLI clients do not send Origin.
			// Browser calls must come from the dedicated console origin.
			if value := r.Header.Get("Origin"); value != "" && value != origin.String() {
				http.Error(w, "Invalid management origin", http.StatusForbidden)
				return
			}
			admin.ServeHTTP(w, r)
			return
		}
		if !strings.EqualFold(r.Host, origin.Host) {
			http.Error(w, "Invalid console host", http.StatusMisdirectedRequest)
			return
		}
		switch {
		case r.URL.Path == "/" || r.URL.Path == consolePrefix:
			http.Redirect(w, r, consolePrefix+"/", http.StatusFound)
		case strings.HasPrefix(r.URL.Path, consolePrefix+"/"):
			w.Header().Set("X-Frame-Options", "DENY")
			ui.ServeHTTP(w, r)
		default:
			http.NotFound(w, r)
		}
	})
}

// Only the existing finance virtual-server transport is available on Docker
// networks. The gateway's administration API is bound to loopback.
func financeTransport(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		const path = "/servers/0272fa0fa3fd5e64b42898a53615960c/mcp/"
		if r.URL.Path != path || r.URL.RawPath != "" || r.URL.RawQuery != "" {
			http.NotFound(w, r)
			return
		}
		switch r.Method {
		case http.MethodGet, http.MethodPost, http.MethodDelete:
		default:
			w.Header().Set("Allow", "GET, POST, DELETE")
			w.WriteHeader(http.StatusMethodNotAllowed)
			return
		}
		if !strings.HasPrefix(r.Header.Get("Authorization"), "Bearer ") {
			w.WriteHeader(http.StatusUnauthorized)
			return
		}
		r.Body = http.MaxBytesReader(w, r.Body, 1<<20)
		r.Header.Del("Cookie")
		next.ServeHTTP(w, r)
	})
}

func serveFinanceTransport(listener net.Listener) {
	target, _ := url.Parse("http://127.0.0.1:4446")
	proxy := &httputil.ReverseProxy{Rewrite: func(request *httputil.ProxyRequest) {
		request.SetURL(target)
	}}
	server := &http.Server{Handler: financeTransport(proxy), ReadHeaderTimeout: 5 * time.Second,
		IdleTimeout: time.Minute, MaxHeaderBytes: 32 << 10}
	if err := server.Serve(listener); err != nil && !errors.Is(err, http.ErrServerClosed) {
		_ = listener.Close()
	}
}
