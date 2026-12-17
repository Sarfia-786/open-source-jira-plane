package main

import (
	"errors"
	"fmt"
	"log"
	"net"
	"net/http"
	"net/http/httputil"
	"net/url"
	"os"
	"regexp"
	"strconv"
	"strings"
	"time"
)

func setting(name, fallback string) string {
	if value := os.Getenv(name); value != "" {
		return value
	}
	return fallback
}

// Keep existing nginx byte limits, including k/m/g suffixes and zero for unlimited.
func bodyLimit(value string) (int64, error) {
	value = strings.ToLower(value)
	multiplier := int64(1)
	for i, suffix := range []string{"k", "m", "g"} {
		if strings.HasSuffix(value, suffix) {
			multiplier <<= 10 * (i + 1)
			value = strings.TrimSuffix(value, suffix)
			break
		}
	}
	n, err := strconv.ParseUint(value, 10, 63)
	if err != nil || n > uint64((1<<63-1)/multiplier) {
		return 0, errors.New("invalid FILE_SIZE_LIMIT")
	}
	return int64(n) * multiplier, nil
}

func handler() (http.Handler, error) {
	limit, err := bodyLimit(setting("FILE_SIZE_LIMIT", "5242880"))
	if err != nil {
		return nil, err
	}
	scheme := os.Getenv("PROXY_EXTERNAL_SCHEME")
	if scheme != "" && scheme != "http" && scheme != "https" {
		return nil, errors.New("invalid PROXY_EXTERNAL_SCHEME")
	}
	bucket := setting("BUCKET_NAME", "uploads")
	if !regexp.MustCompile("^[a-z0-9][a-z0-9.-]*$").MatchString(bucket) {
		return nil, errors.New("invalid BUCKET_NAME")
	}
	routes := map[string]http.Handler{}
	for _, svc := range []struct{ segment, env, fallback string }{
		{"", "WEB_UPSTREAM", "http://web:3000"},
		{"api", "API_UPSTREAM", "http://api:8000"},
		{"god-mode", "ADMIN_UPSTREAM", setting("WEB_UPSTREAM", "http://web:3000")},
		{"spaces", "SPACE_UPSTREAM", "http://space:3000"},
		{"live", "LIVE_UPSTREAM", "http://live:3000"},
		{bucket, "STORAGE_UPSTREAM", "http://plane-minio:9000"},
	} {
		if routes[svc.segment] != nil || svc.segment == "healthz" {
			return nil, errors.New("BUCKET_NAME conflicts with a service route")
		}
		target, err := url.Parse(setting(svc.env, svc.fallback))
		if err != nil || (target.Scheme != "http" && target.Scheme != "https") || target.Hostname() == "" || target.User != nil || (target.Path != "" && target.Path != "/") || target.RawQuery != "" || target.Fragment != "" {
			return nil, fmt.Errorf("%s must be an HTTP(S) origin", svc.env)
		}
		target.Path = ""
		routes[svc.segment] = &httputil.ReverseProxy{
			Rewrite: func(r *httputil.ProxyRequest) {
				r.SetURL(target)
				if svc.segment == bucket {
					// Browser downloads are signed in the query. Keep the storage
					// Host for SigV4 and keep Plane sessions out of the bucket.
					r.Out.Header.Del("Cookie")
					r.Out.Header.Del("X-CSRFToken")
				} else {
					r.Out.Host = r.In.Host
				}
				r.SetXForwarded()
				ip, _, _ := net.SplitHostPort(r.In.RemoteAddr)
				r.Out.Header.Set("X-Real-IP", ip)
				if scheme != "" {
					r.Out.Header.Set("X-Forwarded-Proto", scheme)
				}
			},
			ErrorHandler: func(w http.ResponseWriter, r *http.Request, err error) {
				var tooLarge *http.MaxBytesError
				if errors.As(err, &tooLarge) {
					http.Error(w, "Request body too large", 413)
					return
				}
				log.Printf("%s: %v", svc.env, err)
				http.Error(w, "Upstream unavailable", 502)
			},
		}
	}
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("X-Content-Type-Options", "nosniff")
		w.Header().Set("Referrer-Policy", "no-referrer-when-downgrade")
		w.Header().Set("Permissions-Policy", "interest-cohort=()")
		if r.TLS != nil || scheme == "https" {
			w.Header().Set("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
		}
		if r.URL.Path == "/healthz" {
			w.WriteHeader(http.StatusOK)
			return
		}
		if limit > 0 {
			if r.ContentLength > limit {
				http.Error(w, "Request body too large", 413)
				return
			}
			r.Body = http.MaxBytesReader(w, r.Body, limit)
		}
		segment, _, _ := strings.Cut(strings.TrimPrefix(r.URL.Path, "/"), "/")
		upstream := routes[segment]
		if upstream == nil {
			upstream = routes[""]
		}
		upstream.ServeHTTP(w, r)
	}), nil
}

func main() {
	h, err := handler()
	if err != nil {
		log.Fatal(err)
	}
	server := &http.Server{
		Addr:              ":" + setting("PROXY_PORT", "8080"),
		Handler:           h,
		ReadHeaderTimeout: 10 * time.Second,
		IdleTimeout:       90 * time.Second,
	}
	cert, key := os.Getenv("PROXY_TLS_CERT"), os.Getenv("PROXY_TLS_KEY")
	if (cert == "") != (key == "") {
		log.Fatal("set both PROXY_TLS_CERT and PROXY_TLS_KEY")
	}
	if cert != "" {
		log.Fatal(server.ListenAndServeTLS(cert, key))
	}
	log.Fatal(server.ListenAndServe())
}
