package main

import (
	"context"
	"crypto/tls"
	"crypto/x509"
	"encoding/json"
	"errors"
	"io"
	"log"
	"net"
	"net/http"
	"net/http/httputil"
	"net/url"
	"os"
	"slices"
	"strings"
	"time"
)

const accessTokenHeader = "X-Forwarded-Access-Token"

type settings struct {
	Listen       string `json:"listen"`
	Issuer       string `json:"issuer"`
	IssuerCA     string `json:"issuer_ca"`
	Upstream     string `json:"upstream"`
	UpstreamCA   string `json:"upstream_ca"`
	PrivateHTTP  bool   `json:"private_http"`
	ClientID     string `json:"client_id"`
	ClientSecret string `json:"client_secret"`
	Group        string `json:"group"`
	CookieName   string `json:"cookie_name"`
}

type tokenStatus struct {
	Active   bool     `json:"active"`
	Issuer   string   `json:"iss"`
	ClientID string   `json:"client_id"`
	Groups   []string `json:"groups"`
}

type sessionProxy struct {
	settings settings
	client   *http.Client
	upstream *httputil.ReverseProxy
	recheck  time.Duration
}

func (p *sessionProxy) authorization(ctx context.Context, token string) int {
	form := url.Values{"token": {token}, "token_type_hint": {"access_token"}}
	request, err := http.NewRequestWithContext(ctx, http.MethodPost,
		p.settings.Issuer+"/protocol/openid-connect/token/introspect", strings.NewReader(form.Encode()))
	if err != nil {
		return http.StatusServiceUnavailable
	}
	request.SetBasicAuth(p.settings.ClientID, p.settings.ClientSecret)
	request.Header.Set("Content-Type", "application/x-www-form-urlencoded")

	response, err := p.client.Do(request)
	if err != nil {
		return http.StatusServiceUnavailable
	}
	defer response.Body.Close()
	var status tokenStatus
	if response.StatusCode != http.StatusOK ||
		json.NewDecoder(io.LimitReader(response.Body, 65536)).Decode(&status) != nil {
		return http.StatusServiceUnavailable
	}
	if !status.Active || status.Issuer != p.settings.Issuer || status.ClientID != p.settings.ClientID {
		return http.StatusUnauthorized
	}
	if !slices.Contains(status.Groups, p.settings.Group) {
		return http.StatusForbidden
	}
	return http.StatusOK
}

func (p *sessionProxy) watch(ctx context.Context, cancel context.CancelFunc, token string) {
	ticker := time.NewTicker(p.recheck)
	defer ticker.Stop()
	for {
		select {
		case <-ctx.Done():
			return
		case <-ticker.C:
			if p.authorization(ctx, token) != http.StatusOK {
				cancel()
				return
			}
		}
	}
}

func (p *sessionProxy) ServeHTTP(w http.ResponseWriter, request *http.Request) {
	tokens := request.Header.Values(accessTokenHeader)
	if len(tokens) != 1 || tokens[0] == "" || len(tokens[0]) > 16384 ||
		strings.ContainsAny(tokens[0], " ,\t\r\n") {
		http.Error(w, "Sign in again", http.StatusUnauthorized)
		return
	}
	if status := p.authorization(request.Context(), tokens[0]); status != http.StatusOK {
		http.Error(w, http.StatusText(status), status)
		return
	}

	ctx, cancel := context.WithCancel(request.Context())
	defer cancel()

	// Recheck long-running operations, including upgraded console connections.
	go p.watch(ctx, cancel, tokens[0])
	p.upstream.ServeHTTP(w, request.WithContext(ctx))
}

func secureTarget(rawURL string) (*url.URL, error) {
	target, err := url.Parse(rawURL)
	if err != nil || target.Scheme != "https" || target.Hostname() == "" ||
		target.User != nil || target.RawQuery != "" || target.Fragment != "" {
		return nil, errors.New("invalid HTTPS target")
	}
	return target, nil
}

func transport(caFile string) (*http.Transport, error) {
	certificates, err := os.ReadFile(caFile)
	if err != nil {
		return nil, errors.New("read CA certificate")
	}
	roots := x509.NewCertPool()
	if !roots.AppendCertsFromPEM(certificates) {
		return nil, errors.New("parse CA certificate")
	}
	t := http.DefaultTransport.(*http.Transport).Clone()
	t.Proxy = nil
	t.TLSClientConfig = &tls.Config{RootCAs: roots, MinVersion: tls.VersionTLS12}
	t.ResponseHeaderTimeout = 12 * time.Second
	return t, nil
}

func upstream(config settings) (*url.URL, *http.Transport, error) {
	if !config.PrivateHTTP {
		target, err := secureTarget(config.Upstream)
		if err != nil {
			return nil, nil, err
		}
		clientTransport, err := transport(config.UpstreamCA)
		return target, clientTransport, err
	}

	target, err := url.Parse(config.Upstream)
	if err != nil || target.Scheme != "http" || target.User != nil ||
		target.RawQuery != "" || target.Fragment != "" || config.UpstreamCA != "" {
		return nil, nil, errors.New("invalid private HTTP upstream")
	}
	address := net.ParseIP(target.Hostname())
	if address.To4() == nil || !address.IsPrivate() {
		return nil, nil, errors.New("private HTTP requires a literal RFC1918 IPv4 upstream")
	}
	clientTransport := http.DefaultTransport.(*http.Transport).Clone()
	clientTransport.Proxy = nil
	clientTransport.ResponseHeaderTimeout = 12 * time.Second
	return target, clientTransport, nil
}

func newProxy(config settings) (*sessionProxy, error) {
	host, _, err := net.SplitHostPort(config.Listen)
	if err != nil || !net.ParseIP(host).IsLoopback() {
		return nil, errors.New("listener must use a loopback address")
	}
	if config.ClientID == "" || config.ClientSecret == "" || config.Group == "" || config.CookieName == "" {
		return nil, errors.New("missing client or authorization configuration")
	}
	if _, err := secureTarget(config.Issuer); err != nil || strings.HasSuffix(config.Issuer, "/") {
		return nil, errors.New("invalid issuer")
	}
	issuerTransport, err := transport(config.IssuerCA)
	if err != nil {
		return nil, err
	}
	target, upstreamTransport, err := upstream(config)
	if err != nil {
		return nil, err
	}
	return &sessionProxy{
		settings: config,
		recheck:  time.Second,
		client: &http.Client{
			Transport:     issuerTransport,
			Timeout:       2 * time.Second,
			CheckRedirect: func(*http.Request, []*http.Request) error { return http.ErrUseLastResponse },
		},
		upstream: &httputil.ReverseProxy{
			Transport: upstreamTransport,
			Rewrite: func(request *httputil.ProxyRequest) {
				request.SetURL(target)
				request.SetXForwarded()
				for _, header := range []string{
					accessTokenHeader, "Authorization", "X-Forwarded-User",
					"X-Forwarded-Email", "X-Forwarded-Groups", "X-Forwarded-Preferred-Username",
				} {
					request.Out.Header.Del(header)
				}
				request.Out.Header.Del("Cookie")
				for _, cookie := range request.In.Cookies() {
					if cookie.Name != config.CookieName &&
						!strings.HasPrefix(cookie.Name, config.CookieName+"_") {
						request.Out.AddCookie(cookie)
					}
				}
			},
			ErrorHandler: func(w http.ResponseWriter, r *http.Request, _ error) {
				if r.Context().Err() == nil {
					http.Error(w, "Upstream unavailable", http.StatusBadGateway)
				}
			},
			ErrorLog: log.New(io.Discard, "", 0),
		},
	}, nil
}

func main() {
	if len(os.Args) != 2 {
		log.Fatal("usage: oidc-session-proxy CONFIG")
	}
	data, err := os.ReadFile(os.Args[1])
	if err != nil {
		log.Fatal("unable to read configuration")
	}
	var config settings
	if json.Unmarshal(data, &config) != nil {
		log.Fatal("invalid configuration")
	}
	proxy, err := newProxy(config)
	if err != nil {
		log.Fatal(err)
	}
	server := &http.Server{
		Addr: config.Listen, Handler: proxy,
		ReadHeaderTimeout: 5 * time.Second, IdleTimeout: 60 * time.Second,
		MaxHeaderBytes: 64 << 10,
	}
	log.Fatal(server.ListenAndServe())
}
