package main

import (
	"bufio"
	"encoding/json"
	"encoding/pem"
	"fmt"
	"net"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"sync/atomic"
	"testing"
	"time"
)

func TestPrivateHTTPUpstreamRequiresAnExplicitLiteralAddress(t *testing.T) {
	tests := []struct {
		url     string
		enabled bool
		ok      bool
	}{
		{"http://192.168.10.8:80/", false, false},
		{"http://192.168.10.8:80/", true, true},
		{"http://172.28.10.8:80/", true, true},
		{"http://example.test:80/", true, false},
		{"http://127.0.0.1:80/", true, false},
		{"http://192.168.10.8:80/?next=other", true, false},
	}
	for _, tt := range tests {
		_, _, err := upstream(settings{Upstream: tt.url, PrivateHTTP: tt.enabled})
		if (err == nil) != tt.ok {
			t.Errorf("upstream(%q, enabled=%v) returned %v", tt.url, tt.enabled, err)
		}
	}
}

func testCA(t *testing.T, name string, server *httptest.Server) string {
	t.Helper()
	path := filepath.Join(t.TempDir(), name+".crt")
	cert := pem.EncodeToMemory(&pem.Block{Type: "CERTIFICATE", Bytes: server.Certificate().Raw})
	if err := os.WriteFile(path, cert, 0600); err != nil {
		t.Fatal(err)
	}
	return path
}

func TestRevocationBlocksRequestsAndClosesUpgradedConnection(t *testing.T) {
	var active atomic.Bool
	active.Store(true)
	var group atomic.Value
	group.Store("admins")
	var issuerURL string
	issuer := httptest.NewTLSServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		clientID, secret, ok := r.BasicAuth()
		if !ok || clientID != "proxy" || secret != "test-client-secret" || r.FormValue("token") != "test-access-token" {
			http.Error(w, "unexpected introspection request", http.StatusBadRequest)
			return
		}
		json.NewEncoder(w).Encode(tokenStatus{
			Active: active.Load(), Issuer: issuerURL, ClientID: clientID,
			Groups: []string{group.Load().(string)},
		})
	}))
	defer issuer.Close()
	issuerURL = issuer.URL

	var upstreamRequests atomic.Int32
	upstream := httptest.NewTLSServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		upstreamRequests.Add(1)
		if r.Header.Get(accessTokenHeader) != "" || r.Header.Get("Authorization") != "" ||
			r.Header.Get("X-Forwarded-User") != "" || r.Header.Get("Cookie") != "PVEAuthCookie=native" {
			http.Error(w, "unexpected upstream headers", http.StatusBadRequest)
			return
		}
		if r.Header.Get("Upgrade") != "websocket" {
			w.WriteHeader(http.StatusNoContent)
			return
		}
		conn, rw, err := http.NewResponseController(w).Hijack()
		if err != nil {
			t.Error(err)
			return
		}
		defer conn.Close()
		fmt.Fprint(rw, "HTTP/1.1 101 Switching Protocols\r\nConnection: Upgrade\r\nUpgrade: websocket\r\n\r\n")
		if err := rw.Flush(); err != nil {
			t.Error(err)
			return
		}
		rw.ReadByte()
	}))
	defer upstream.Close()

	proxy, err := newProxy(settings{
		Listen: "127.0.0.1:4181", Issuer: issuerURL, IssuerCA: testCA(t, "issuer", issuer),
		Upstream: upstream.URL, UpstreamCA: testCA(t, "upstream", upstream),
		ClientID: "proxy", ClientSecret: "test-client-secret", Group: "admins",
		CookieName: "_oauth2_proxy",
	})
	if err != nil {
		t.Fatal(err)
	}
	proxy.recheck = 20 * time.Millisecond
	frontend := httptest.NewServer(proxy)
	defer frontend.Close()

	call := func(token string, expectedStatus int) {
		t.Helper()
		request, err := http.NewRequest(http.MethodGet, frontend.URL, nil)
		if err != nil {
			t.Fatal(err)
		}
		request.Header.Set(accessTokenHeader, token)
		request.Header.Set("Authorization", "Bearer should-not-reach-upstream")
		request.Header.Set("X-Forwarded-User", "should-not-reach-upstream")
		request.Header.Set("Cookie", "_oauth2_proxy=session; _oauth2_proxy_1=chunk; PVEAuthCookie=native")
		response, err := frontend.Client().Do(request)
		if err != nil {
			t.Fatal(err)
		}
		response.Body.Close()
		if response.StatusCode != expectedStatus {
			t.Fatalf("status %d, want %d", response.StatusCode, expectedStatus)
		}
	}

	call("", http.StatusUnauthorized)
	group.Store("users")
	call("test-access-token", http.StatusForbidden)
	group.Store("admins")
	call("test-access-token", http.StatusNoContent)

	conn, err := net.DialTimeout("tcp", strings.TrimPrefix(frontend.URL, "http://"), time.Second)
	if err != nil {
		t.Fatal(err)
	}
	defer conn.Close()
	conn.SetDeadline(time.Now().Add(time.Second))
	fmt.Fprint(conn, "GET / HTTP/1.1\r\nHost: localhost\r\nConnection: Upgrade\r\nUpgrade: websocket\r\n"+
		"X-Forwarded-Access-Token: test-access-token\r\nCookie: PVEAuthCookie=native\r\n\r\n")
	buffer := bufio.NewReader(conn)
	upgraded, err := http.ReadResponse(buffer, nil)
	if err != nil || upgraded.StatusCode != http.StatusSwitchingProtocols {
		t.Fatalf("WebSocket upgrade failed: %v", err)
	}

	active.Store(false)
	call("test-access-token", http.StatusUnauthorized)
	if _, err := buffer.ReadByte(); err == nil || !strings.Contains(err.Error(), "EOF") {
		t.Fatalf("upgraded connection remained open after revocation: %v", err)
	}
	if upstreamRequests.Load() != 2 {
		t.Fatalf("unauthorized requests reached upstream: %d total", upstreamRequests.Load())
	}

	issuer.Close()
	call("test-access-token", http.StatusServiceUnavailable)
}
