// Dedicated offline SaaS process. No API keys, database, cron, Agent or trade transport.
package main

import (
	"context"
	"fmt"
	"os"
	"quantsaas/internal/saas/ms275ereview"
)

func main() {
	if len(os.Args) != 2 {
		fmt.Fprintln(os.Stderr, "usage: saas-ms275e review|backtest")
		os.Exit(2)
	}
	if err := ms275ereview.Serve(context.Background(), os.Args[1], os.Stdin, os.Stdout); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}
