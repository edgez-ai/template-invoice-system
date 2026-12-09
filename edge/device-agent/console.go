package accesscontrol

import (
	"context"
	"encoding/json"
	"errors"
	"io"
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

func deviceConsole(admin http.Handler, origin *url.URL, local bool) http.Handler {
	target, _ := url.Parse(uiUpstream)
	proxy := httputil.ReverseProxy{
		Rewrite: func(request *httputil.ProxyRequest) {
			request.SetURL(target)
			request.Out.Host = origin.Host
			request.Out.Header.Set("X-Forwarded-Proto", "https")
			request.Out.Header.Set("X-Forwarded-Host", origin.Host)
			request.Out.Header.Del("Authorization")
			// Use the header already carried by EdgeZ application ingress.
			request.Out.Header.Del("X-CSRF-Token")
			if value := request.In.Header.Get("X-Frappe-CSRF-Token"); value != "" {
				request.Out.Header.Set("X-CSRF-Token", value)
			}
			request.Out.Header.Del("X-Frappe-CSRF-Token")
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
		if (local && !localManagementPeer(r.RemoteAddr)) || (!local && !loopbackPeer(r.RemoteAddr)) {
			http.Error(w, "LAN source required", http.StatusForbidden)
			return
		}
		if local && strings.HasPrefix(r.URL.Path, "/api/") {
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
			if r.Method != http.MethodGet && r.Method != http.MethodHead && r.Header.Get("Origin") != origin.String() {
				http.Error(w, "Invalid console origin", http.StatusForbidden)
				return
			}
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

type consoleAdminContext struct{}

func loopbackPeer(address string) bool {
	host, _, err := net.SplitHostPort(address)
	ip := net.ParseIP(host)
	return err == nil && ip != nil && ip.IsLoopback()
}

func consoleIdentity(ctx context.Context, bearer string) (string, bool) {
	client := &http.Client{Timeout: 4 * time.Second, CheckRedirect: func(*http.Request, []*http.Request) error {
		return http.ErrUseLastResponse
	}, Transport: &http.Transport{}}
	request, err := http.NewRequestWithContext(ctx, http.MethodGet, "http://127.0.0.1:4446/auth/email/me", nil)
	if err != nil {
		return "", false
	}
	request.Header.Set("Authorization", bearer)
	response, err := client.Do(request)
	if err != nil {
		return "", false
	}
	defer response.Body.Close()
	var profile struct {
		Email                  string `json:"email"`
		Admin                  bool   `json:"is_admin"`
		Active                 bool   `json:"is_active"`
		PasswordChangeRequired bool   `json:"password_change_required"`
	}
	if response.StatusCode != http.StatusOK || json.NewDecoder(io.LimitReader(response.Body, 8192)).Decode(&profile) != nil {
		return "", false
	}
	return profile.Email, profile.Email != "" && profile.Admin && profile.Active && !profile.PasswordChangeRequired
}

func consoleDeviceAPI(e *Engine, identify func(context.Context, string) (string, bool)) http.Handler {
	admin := e.AdminHandler()
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Cache-Control", "no-store")
		if !loopbackPeer(r.RemoteAddr) {
			http.Error(w, "Local console required", http.StatusForbidden)
			return
		}
		switch r.Method + " " + r.URL.Path {
		case "GET /api/policy", "PUT /api/policy",
			"GET /api/bindings", "PUT /api/bindings", "DELETE /api/bindings",
			"GET /api/lan", "POST /api/lan":
		default:
			http.NotFound(w, r)
			return
		}
		bearer := r.Header.Get("Authorization")
		actor, ok := "", false
		if strings.HasPrefix(bearer, "Bearer ") {
			actor, ok = identify(r.Context(), bearer)
		}
		audit := Audit{Actor: actor, Action: "console." + r.Method, Target: r.URL.Path, Decision: "allow"}
		if !ok {
			audit.Actor = "unverified"
			audit.Decision = "deny"
		}
		if err := e.record(audit); err != nil {
			http.Error(w, "Audit unavailable", http.StatusServiceUnavailable)
			return
		}
		if !ok {
			http.Error(w, "ContextForge platform administrator required", http.StatusForbidden)
			return
		}
		admin.ServeHTTP(w, r.WithContext(context.WithValue(r.Context(), consoleAdminContext{}, actor)))
	})
}

func serveConsole(listener net.Listener, handler http.Handler) {
	server := &http.Server{Handler: handler, ReadHeaderTimeout: 5 * time.Second,
		ReadTimeout: 20 * time.Second, IdleTimeout: time.Minute, MaxHeaderBytes: 32 << 10}
	_ = server.Serve(listener)
}
