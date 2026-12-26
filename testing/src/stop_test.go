package main

import (
	"bufio"
	"os/exec"
	"testing"
	"time"
)

func TestStopChild(t *testing.T) {
	for _, stallReader := range []bool{false, true} {
		cmd := exec.Command("/bin/sh", "-c", "trap '' INT; echo ready; exec sleep 60")
		out, err := cmd.StdoutPipe()
		if err != nil {
			t.Fatal(err)
		}
		if err := cmd.Start(); err != nil {
			t.Fatal(err)
		}
		defer cmd.Process.Kill()
		if !bufio.NewScanner(out).Scan() {
			t.Fatal("child did not start")
		}
		done := make(chan int, 1)
		reaped := make(chan struct{})
		go func() {
			_ = cmd.Wait()
			close(reaped)
			if !stallReader {
				done <- cmd.ProcessState.ExitCode()
			}
		}()
		if stopChild(cmd.Process, done, 200*time.Millisecond) == stallReader {
			t.Fatal("unexpected completion state")
		}
		select {
		case <-reaped:
		case <-time.After(2 * time.Second):
			t.Fatal("child not reaped")
		}
	}
}
