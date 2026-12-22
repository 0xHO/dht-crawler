package fts_test

import (
	"errors"
	"fmt"
	"math/rand"
	"reflect"
	"strings"
	"testing"
	"testing/quick"

	"github.com/0xHO/dhtcrawler/internal/database/fts"
)

// tsqueryTokens splits a tsquery string into lexemes, operators and
// parentheses. Parentheses are single-character tokens even when glued to the
// next token ("(! x)"); single-quoted lexemes (with doubled-quote escapes) are
// kept together.
func tsqueryTokens(s string) []string {
	isSeparator := func(c byte) bool {
		return c == ' ' || c == '(' || c == ')' || c == '!' || c == '&' || c == '|'
	}

	var tokens []string

	for i := 0; i < len(s); {
		switch {
		case s[i] == ' ':
			i++
		case s[i] == '\'':
			j := i + 1
			for j < len(s) {
				if s[j] == '\'' {
					if j+1 < len(s) && s[j+1] == '\'' {
						j += 2
						continue
					}

					j++

					break
				}

				j++
			}

			tokens = append(tokens, s[i:j])
			i = j
		case strings.HasPrefix(s[i:], "<->"):
			tokens = append(tokens, "<->")
			i += 3
		case isSeparator(s[i]):
			tokens = append(tokens, s[i:i+1])
			i++
		default:
			j := i
			for j < len(s) && !isSeparator(s[j]) {
				j++
			}

			tokens = append(tokens, s[i:j])
			i = j
		}
	}

	return tokens
}

func isTsqueryOperator(token string) bool {
	switch token {
	case "&", "|", "<->", "!":
		return true
	}

	return false
}

// validateTsquery accepts the empty query and any well-formed infix expression
// over lexemes, !, parentheses and the binary operators &, | and <->.
func validateTsquery(s string) error {
	tokens := tsqueryTokens(s)
	pos := 0

	var parseExpr, parseTerm func() error

	parseTerm = func() error {
		if pos >= len(tokens) {
			return errors.New("unexpected end of query")
		}

		switch token := tokens[pos]; {
		case token == "!":
			pos++

			return parseTerm()
		case token == "(":
			pos++

			if err := parseExpr(); err != nil {
				return err
			}

			if pos >= len(tokens) || tokens[pos] != ")" {
				return errors.New("missing closing parenthesis")
			}

			pos++

			return nil
		case isTsqueryOperator(token) || token == ")":
			return fmt.Errorf("unexpected %q", token)
		default:
			pos++

			return nil
		}
	}

	parseExpr = func() error {
		if err := parseTerm(); err != nil {
			return err
		}

		for pos < len(tokens) && isTsqueryOperator(tokens[pos]) && tokens[pos] != "!" {
			operator := tokens[pos]
			pos++

			if err := parseTerm(); err != nil {
				return fmt.Errorf("after %q: %w", operator, err)
			}
		}

		return nil
	}

	if len(tokens) == 0 {
		return nil
	}

	if err := parseExpr(); err != nil {
		return err
	}

	if pos != len(tokens) {
		return fmt.Errorf("trailing tokens %v", tokens[pos:])
	}

	return nil
}

const testWord = "foo"

type appQuery string

func (appQuery) Generate(r *rand.Rand, _ int) reflect.Value {
	pieces := []string{
		testWord, "Bar", "\u65e5\u672c\u8a9e", "&eacute;", "café", "&", "|", ".", "!", "*",
		"(", ")", "\"make me a\"", "x", "-", "+", "  ", "'",
	}

	var b strings.Builder

	for range r.Intn(12) {
		_, _ = b.WriteString(pieces[r.Intn(len(pieces))])
		if r.Intn(3) > 0 {
			_, _ = b.WriteString(" ")
		}
	}

	return reflect.ValueOf(appQuery(b.String()))
}

// TestAppQueryToTsqueryAlwaysWellFormed is the general form of the
// "&eacute;" regression: whatever the app query, the emitted tsquery must be
// parseable (no leading, trailing or adjacent binary operators, balanced
// parentheses).
func TestAppQueryToTsqueryAlwaysWellFormed(t *testing.T) {
	t.Parallel()

	property := func(q appQuery) bool {
		out := fts.AppQueryToTsquery(string(q))
		if err := validateTsquery(out); err != nil {
			t.Logf("input %q -> output %q: %s", string(q), out, err)

			return false
		}

		return true
	}

	if err := quick.Check(property, &quick.Config{MaxCount: 5000}); err != nil {
		t.Error(err)
	}
}
