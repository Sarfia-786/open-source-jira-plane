package main

import (
	"fmt"
	"io"
	"net/http"
	"net/http/httptest"
	"strings"
	"sync"
	"testing"
)

func TestBodyLimitBoundaries(t *testing.T) {
	for s, want := range map[string]int64{"0": 0, "2K": 2048, "3m": 3 << 20, "1g": 1 << 30, "9223372036854775807": 1<<63 - 1} {
		if got, err := bodyLimit(s); err != nil || got != want {
			t.Errorf("%s returned %d, %v", s, got, err)
		}
	}
	for _, s := range []string{"", "-1", "8mb", "9223372036854775808", "8589934592g"} {
		if _, err := bodyLimit(s); err == nil {
			t.Errorf("accepted invalid size %q", s)
		}
	}
}

// Share one real handler across simultaneous signed downloads and authenticated API calls.
func TestConcurrentSessionIsolation(t *testing.T) {
	upstream := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		_, _ = fmt.Fprintf(w, "%s|%s|%s", r.RequestURI, r.Header.Get("Cookie"), r.Header.Get("X-CSRFToken"))
	}))
	defer upstream.Close()
	for key, value := range map[string]string{"BUCKET_NAME": "private", "STORAGE_UPSTREAM": upstream.URL, "API_UPSTREAM": upstream.URL} {
		t.Setenv(key, value)
	}
	h, err := handler()
	if err != nil {
		t.Fatal(err)
	}
	proxy := httptest.NewServer(h)
	defer proxy.Close()
	var group sync.WaitGroup
	start := make(chan struct{})
	for i := range 32 {
		group.Add(1)
		go func() {
			defer group.Done()
			id := fmt.Sprint(i)
			path := "/api/items/" + id
			secret := "session=" + id + "|token-" + id
			if i%2 == 0 {
				path = "/private/a%20b?X-Amz-Signature=ab%2B" + id
				secret = "|"
			}
			req, err := http.NewRequest(http.MethodGet, proxy.URL+path, nil)
			if err != nil {
				t.Error(err)
				return
			}
			req.Header.Set("Cookie", "session="+id)
			req.Header.Set("X-CSRFToken", "token-"+id)
			<-start
			resp, err := proxy.Client().Do(req)
			if err != nil {
				t.Error(err)
				return
			}
			defer resp.Body.Close()
			body, err := io.ReadAll(resp.Body)
			if err != nil || resp.StatusCode != http.StatusOK || string(body) != strings.Join([]string{path, secret}, "|") {
				t.Errorf("request %d had wrong URI or credential boundary, code %d: %v", i, resp.StatusCode, err)
			}
		}()
	}
	close(start)
	group.Wait()
}
