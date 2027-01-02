//go:build portfolio_install

package main

import (
	"bufio"
	"context"
	"fmt"
	"net"
	"net/http"
	"os"
	"os/signal"
	"path/filepath"
	"quantsaas/internal/saas/api"
	"time"
)

func launch() error {
	file, err := os.Executable()
	if err != nil {
		return err
	}
	root := filepath.Dir(file)
	lis, err := net.Listen("tcp4", "127.0.0.1:0")
	if err != nil {
		return err
	}
	defer lis.Close()
	host := lis.Addr().String()
	handler, release, err := api.DemoServer(root, host)
	if err != nil {
		return err
	}
	defer release()
	s := http.Server{Handler: handler, ReadHeaderTimeout: 4 * time.Second, ReadTimeout: 10 * time.Second, WriteTimeout: 45 * time.Second}
	ctx, cancel := signal.NotifyContext(context.Background(), os.Interrupt)
	defer cancel()
	go func() { _, _ = bufio.NewReader(os.Stdin).ReadString('\n'); cancel() }()
	done := make(chan error, 1)
	go func() { done <- s.Serve(lis) }()
	fmt.Println("PAPER http://" + host)
	select {
	case err := <-done:
		return err
	case <-ctx.Done():
		shutdown, stop := context.WithTimeout(context.Background(), 10*time.Second)
		defer stop()
		return s.Shutdown(shutdown)
	}
}
func main() {
	if e := launch(); e != nil {
		fmt.Fprintln(os.Stderr, e)
		os.Exit(1)
	}
}
