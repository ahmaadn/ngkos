package mailer

import (
	"context"
	"encoding/json"
	"errors"
	"io"
	"log/slog"
	"net/http"
	"net/http/httptest"
	"net/url"
	"testing"

	"github.com/resend/resend-go/v4"

	"ngkos/api/internal/config"
)

func TestNewSelectsNoopOrResend(t *testing.T) {
	noop := New(config.EmailConfig{}, slog.New(slog.NewTextHandler(io.Discard, nil)))
	if _, ok := noop.(*NoopSender); !ok {
		t.Fatalf("expected *NoopSender when ResendAPIKey is empty, got %T", noop)
	}

	id, err := noop.Send(context.Background(), Message{
		To:      []string{"user@example.com"},
		Subject: "Test",
		Text:    "Hello",
	})
	if err != nil || id != "" {
		t.Fatalf("NoopSender.Send() = (%q, %v), want (\"\", nil)", id, err)
	}

	active := New(config.EmailConfig{
		ResendAPIKey: "re_test_123",
		From:         "Ngkos <noreply@mail.ahmaadn.my.id>",
	}, nil)
	if _, ok := active.(*ResendSender); !ok {
		t.Fatalf("expected *ResendSender when ResendAPIKey is set, got %T", active)
	}
}

func TestResendSenderSendSuccess(t *testing.T) {
	var gotAuth string
	var gotPath string
	var gotBody map[string]any

	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		gotAuth = r.Header.Get("Authorization")
		gotPath = r.Method + " " + r.URL.Path
		if err := json.NewDecoder(r.Body).Decode(&gotBody); err != nil {
			t.Fatalf("decode request body: %v", err)
		}
		w.Header().Set("Content-Type", "application/json")
		_, _ = w.Write([]byte(`{"id":"email_12345"}`))
	}))
	defer srv.Close()

	client := resend.NewCustomClient(srv.Client(), "re_test_secret")
	parsedURL, err := url.Parse(srv.URL)
	if err != nil {
		t.Fatalf("url.Parse() error: %v", err)
	}
	client.BaseURL = parsedURL

	sender := NewResendWithClient(client, "", "support@mail.ahmaadn.my.id")
	id, err := sender.Send(context.Background(), Message{
		To:      []string{"  budi@example.com "},
		Subject: "Reset Password Ngkos",
		HTML:    "<p>Klik link reset</p>",
		Text:    "Gunakan token reset",
		Tags:    map[string]string{"category": "password_reset"},
	})
	if err != nil {
		t.Fatalf("Send() unexpected error: %v", err)
	}
	if id != "email_12345" {
		t.Fatalf("Send() id = %q, want %q", id, "email_12345")
	}
	if gotAuth != "Bearer re_test_secret" {
		t.Fatalf("Authorization = %q, want Bearer re_test_secret", gotAuth)
	}
	if gotPath != "POST /emails" {
		t.Fatalf("request = %q, want POST /emails", gotPath)
	}
	if gotBody["from"] != DefaultFrom {
		t.Fatalf("from = %v, want %q", gotBody["from"], DefaultFrom)
	}
	if gotBody["reply_to"] != "support@mail.ahmaadn.my.id" {
		t.Fatalf("reply_to = %v, want support@mail.ahmaadn.my.id", gotBody["reply_to"])
	}
}

func TestResendSenderValidationAndAPIError(t *testing.T) {
	sender := NewResend("re_test_secret", DefaultFrom, "")

	if _, err := sender.Send(context.Background(), Message{Subject: "Hi", Text: "Body"}); !errors.Is(err, ErrInvalidMessage) {
		t.Fatalf("missing recipients error = %v, want ErrInvalidMessage", err)
	}
	if _, err := sender.Send(context.Background(), Message{To: []string{"a@b.com"}, Text: "Body"}); !errors.Is(err, ErrInvalidMessage) {
		t.Fatalf("missing subject error = %v, want ErrInvalidMessage", err)
	}
	if _, err := sender.Send(context.Background(), Message{To: []string{"a@b.com"}, Subject: "Hi"}); !errors.Is(err, ErrInvalidMessage) {
		t.Fatalf("missing body error = %v, want ErrInvalidMessage", err)
	}

	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		w.Header().Set("Content-Type", "application/json")
		w.WriteHeader(http.StatusUnprocessableEntity)
		_, _ = w.Write([]byte(`{"statusCode":422,"message":"Invalid from field","name":"validation_error"}`))
	}))
	defer srv.Close()

	client := resend.NewCustomClient(srv.Client(), "re_test_secret")
	parsedURL, _ := url.Parse(srv.URL)
	client.BaseURL = parsedURL

	errSender := NewResendWithClient(client, DefaultFrom, "")
	if _, err := errSender.Send(context.Background(), Message{
		To:      []string{"a@b.com"},
		Subject: "Hi",
		Text:    "Body",
	}); err == nil {
		t.Fatal("expected error when Resend API returns 422")
	}
}

func TestResendSenderSendWithTemplate(t *testing.T) {
	var gotBody map[string]any

	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if err := json.NewDecoder(r.Body).Decode(&gotBody); err != nil {
			t.Fatalf("decode request body: %v", err)
		}
		w.Header().Set("Content-Type", "application/json")
		_, _ = w.Write([]byte(`{"id":"email_tpl_1"}`))
	}))
	defer srv.Close()

	client := resend.NewCustomClient(srv.Client(), "re_test_secret")
	parsedURL, _ := url.Parse(srv.URL)
	client.BaseURL = parsedURL

	sender := NewResendWithClient(client, DefaultFrom, "")
	id, err := sender.Send(context.Background(), Message{
		To:      []string{"sari@example.com"},
		Subject: "Reset Kata Sandi",
		Template: &Template{
			ID: "password-reset",
			Variables: map[string]any{
				"NAME":            "Sari",
				"TOKEN":           "tok_123",
				"EXPIRES_MINUTES": 30,
			},
		},
	})
	if err != nil {
		t.Fatalf("Send() with template unexpected error: %v", err)
	}
	if id != "email_tpl_1" {
		t.Fatalf("id = %q, want email_tpl_1", id)
	}
	tpl, ok := gotBody["template"].(map[string]any)
	if !ok || tpl["id"] != "password-reset" {
		t.Fatalf("template payload = %#v, want id=password-reset", gotBody["template"])
	}
	vars, ok := tpl["variables"].(map[string]any)
	if !ok || vars["NAME"] != "Sari" || vars["TOKEN"] != "tok_123" {
		t.Fatalf("template variables = %#v", tpl["variables"])
	}
}
