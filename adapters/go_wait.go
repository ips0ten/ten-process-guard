package main

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"os"
	"os/exec"
	"strconv"
	"time"
)

func main() {
	delay, err := strconv.Atoi(os.Args[1])
	if err != nil {
		panic(err)
	}
	budget, err := strconv.ParseFloat(os.Args[2], 64)
	if err != nil {
		panic(err)
	}
	ctx, cancel := context.WithTimeout(context.Background(), time.Duration(budget*float64(time.Second)))
	defer cancel()
	cmd := exec.CommandContext(ctx, os.Args[3], os.Args[4:]...)
	cmd.WaitDelay = time.Duration(delay) * time.Millisecond
	var out, stderr bytes.Buffer
	cmd.Stdout, cmd.Stderr = &out, &stderr
	err = cmd.Run()
	outcome := "completed"
	switch {
	case errors.Is(err, exec.ErrWaitDelay):
		outcome = "pipe_deadline"
	case ctx.Err() != nil && err != nil:
		outcome = "timeout"
	case err != nil:
		var exit *exec.ExitError
		if !errors.As(err, &exit) {
			outcome = "error"
		}
	}
	var rc *int
	if cmd.ProcessState != nil {
		n := cmd.ProcessState.ExitCode()
		rc = &n
	}
	json.NewEncoder(os.Stdout).Encode(map[string]any{
		"outcome": outcome, "returncode": rc, "stdout": out.String(), "stderr": stderr.String(),
	})
}
