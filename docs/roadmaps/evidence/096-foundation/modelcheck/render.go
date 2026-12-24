// Synthetic QA only. Caller verifies the template blob digest before execution.
package main

import (
	"bytes"
	"encoding/json"
	"fmt"
	"os"
	"text/template"
)

type Message struct {
	Role      string
	Content   string
	ToolCalls []any
}
type Input struct {
	System   string
	Messages []Message
	Tools    []any
	Response string
	Prompt   string
}

func main() {
	src, err := os.ReadFile(os.Args[1])
	if err != nil {
		panic(err)
	}
	t := template.Must(template.New("").Option("missingkey=zero").Parse(string(src)))
	var suite [][]Message
	if err := json.NewDecoder(os.Stdin).Decode(&suite); err != nil {
		panic(err)
	}
	for _, turns := range suite {
		if turns[0].Role != "system" {
			panic("System required")
		}
		var rendered bytes.Buffer
		if err := t.Execute(&rendered, Input{System: turns[0].Content, Messages: turns}); err != nil {
			panic(err)
		}
		raw, _ := json.Marshal(rendered.String())
		fmt.Println(string(raw))
	}
}
