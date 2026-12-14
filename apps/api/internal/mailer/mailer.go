// Package mailer provides transactional email delivery backed by Resend.
package mailer

import (
	"context"
	"errors"
	"fmt"
	"log/slog"
	"sort"
	"strings"

	"github.com/resend/resend-go/v4"

	"ngkos/api/internal/config"
)

// DefaultFrom is the default sender address on the verified mail.ahmaadn.my.id domain.
const DefaultFrom = "Ngkos <noreply@mail.ahmaadn.my.id>"

var (
	// ErrInvalidMessage indicates missing required fields on an outbound email.
	ErrInvalidMessage = errors.New("invalid email message")
	// ErrMissingAPIKey indicates Resend was initialized without an API key.
	ErrMissingAPIKey = errors.New("resend api key is required")
)

// Template identifies a Resend hosted template (by ID or alias) and its variables.
type Template struct {
	ID        string
	Variables map[string]any
}

// Message represents an outbound transactional email.
type Message struct {
	To       []string
	Subject  string
	HTML     string
	Text     string
	Template *Template
	ReplyTo  string
	Tags     map[string]string
}

// Sender sends transactional emails and returns the provider message ID.
type Sender interface {
	Send(ctx context.Context, msg Message) (string, error)
}

// New constructs a Resend-backed Sender when RESEND_API_KEY is configured, or a no-op logger otherwise.
func New(cfg config.EmailConfig, logger *slog.Logger) Sender {
	if logger == nil {
		logger = slog.Default()
	}
	apiKey := strings.TrimSpace(cfg.ResendAPIKey)
	if apiKey == "" {
		return &NoopSender{logger: logger}
	}
	return NewResend(apiKey, cfg.From, cfg.ReplyTo)
}

// ResendSender delivers emails via the Resend Go SDK (github.com/resend/resend-go/v4).
type ResendSender struct {
	client  *resend.Client
	from    string
	replyTo string
}

// NewResend constructs a ResendSender using the given API key, default From address, and optional Reply-To.
func NewResend(apiKey, from, replyTo string) *ResendSender {
	return NewResendWithClient(resend.NewClient(strings.TrimSpace(apiKey)), from, replyTo)
}

// NewResendWithClient constructs a ResendSender with a caller-supplied *resend.Client (useful for testing).
func NewResendWithClient(client *resend.Client, from, replyTo string) *ResendSender {
	trimmedFrom := strings.TrimSpace(from)
	if trimmedFrom == "" {
		trimmedFrom = DefaultFrom
	}
	return &ResendSender{
		client:  client,
		from:    trimmedFrom,
		replyTo: strings.TrimSpace(replyTo),
	}
}

// Send dispatches msg through Resend's Emails API and returns the created email ID.
func (s *ResendSender) Send(ctx context.Context, msg Message) (string, error) {
	if s == nil || s.client == nil {
		return "", ErrMissingAPIKey
	}

	to := cleanRecipients(msg.To)
	if len(to) == 0 {
		return "", fmt.Errorf("%w: at least one recipient is required", ErrInvalidMessage)
	}
	hasTemplate := msg.Template != nil && strings.TrimSpace(msg.Template.ID) != ""
	subject := strings.TrimSpace(msg.Subject)
	if subject == "" && !hasTemplate {
		return "", fmt.Errorf("%w: subject is required", ErrInvalidMessage)
	}
	if !hasTemplate && strings.TrimSpace(msg.HTML) == "" && strings.TrimSpace(msg.Text) == "" {
		return "", fmt.Errorf("%w: html, text, or template is required", ErrInvalidMessage)
	}

	replyTo := strings.TrimSpace(msg.ReplyTo)
	if replyTo == "" {
		replyTo = s.replyTo
	}

	var tpl *resend.EmailTemplate
	if hasTemplate {
		tpl = &resend.EmailTemplate{
			Id:        strings.TrimSpace(msg.Template.ID),
			Variables: msg.Template.Variables,
		}
	}

	req := &resend.SendEmailRequest{
		From:     s.from,
		To:       to,
		Subject:  subject,
		Html:     msg.HTML,
		Text:     msg.Text,
		Template: tpl,
		ReplyTo:  replyTo,
		Tags:     buildTags(msg.Tags),
	}

	resp, err := s.client.Emails.SendWithContext(ctx, req)
	if err != nil {
		return "", fmt.Errorf("resend send email: %w", err)
	}
	return resp.Id, nil
}

// NoopSender logs skipped email deliveries when RESEND_API_KEY is unset.
type NoopSender struct {
	logger *slog.Logger
}

// Send logs the skipped email delivery and returns an empty message ID without error.
func (s *NoopSender) Send(ctx context.Context, msg Message) (string, error) {
	if s != nil && s.logger != nil {
		s.logger.WarnContext(ctx, "email delivery skipped because RESEND_API_KEY is not configured",
			"to", cleanRecipients(msg.To),
			"subject", strings.TrimSpace(msg.Subject),
		)
	}
	return "", nil
}

func cleanRecipients(raw []string) []string {
	out := make([]string, 0, len(raw))
	for _, r := range raw {
		if trimmed := strings.TrimSpace(r); trimmed != "" {
			out = append(out, trimmed)
		}
	}
	return out
}

func buildTags(tags map[string]string) []resend.Tag {
	if len(tags) == 0 {
		return nil
	}
	keys := make([]string, 0, len(tags))
	for k := range tags {
		keys = append(keys, k)
	}
	sort.Strings(keys)

	out := make([]resend.Tag, 0, len(keys))
	for _, k := range keys {
		out = append(out, resend.Tag{Name: k, Value: tags[k]})
	}
	return out
}
