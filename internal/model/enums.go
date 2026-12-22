package model

import "strings"

//revive:disable:line-length-limit

//go:generate go run github.com/abice/go-enum --marshal --names --nocase --nocomments --sql --sqlnullstr --values -t enums.gql.tmpl -f facet_logic.go -f file_type.go -f files_status.go

//nolint:unused // referenced from enums.gql.tmpl, not from Go code
func removeEnumPrefixes(names ...string) []string {
	result := make([]string, len(names))
	for i, name := range names {
		result[i] = name[1:]
	}

	return result
}

func namesToLower(names ...string) []string {
	result := make([]string, len(names))
	for i, name := range names {
		result[i] = strings.ToLower(name)
	}

	return result
}
