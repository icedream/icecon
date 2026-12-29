package rcon

import (
	"errors"
	"net"
	"testing"
	"time"
)

func listenTestUDP(t *testing.T) *net.UDPConn {
	t.Helper()
	server, err := net.ListenUDP("udp4", &net.UDPAddr{IP: net.IPv4(127, 0, 0, 1), Port: 0})
	if err != nil {
		t.Fatalf("ListenUDP: %v", err)
	}
	t.Cleanup(func() { server.Close() })
	return server
}

func newTestClient(t *testing.T, address string) *Client {
	t.Helper()
	client := NewRconClient()
	if err := client.InitSocket(); err != nil {
		t.Fatalf("InitSocket: %v", err)
	}
	if err := client.SetSocketAddr(address); err != nil {
		client.Release()
		t.Fatalf("SetSocketAddr: %v", err)
	}
	client.SetPassword("test-password")
	t.Cleanup(client.Release)
	return client
}

func TestReceiveTimeoutExpires(t *testing.T) {
	server := listenTestUDP(t)
	go func() {
		buffer := make([]byte, 1024)
		_, _, _ = server.ReadFromUDP(buffer)
	}()

	client := newTestClient(t, server.LocalAddr().String())
	if err := client.Send("status"); err != nil {
		t.Fatalf("Send: %v", err)
	}

	client.SetReceiveTimeout(100 * time.Millisecond)
	msg, err := client.Receive()
	if err == nil {
		t.Fatal("expected a timeout error")
	}
	var netErr net.Error
	if !errors.As(err, &netErr) || !netErr.Timeout() {
		t.Fatalf("expected a network timeout, got %v", err)
	}
	if msg != nil {
		t.Fatalf("expected no message, got %v", msg)
	}
}

func TestReceiveTimeoutReceivesResponse(t *testing.T) {
	server := listenTestUDP(t)
	go func() {
		buffer := make([]byte, 1024)
		_, peer, err := server.ReadFromUDP(buffer)
		if err != nil {
			return
		}
		_, _ = server.WriteToUDP([]byte("\xff\xff\xff\xffprint ok\x00"), peer)
	}()

	client := newTestClient(t, server.LocalAddr().String())
	if err := client.Send("status"); err != nil {
		t.Fatalf("Send: %v", err)
	}

	client.SetReceiveTimeout(time.Second)
	msg, err := client.Receive()
	if err != nil {
		t.Fatalf("Receive: %v", err)
	}
	if msg.Name != "print" || string(msg.Data) != "ok" {
		t.Fatalf("unexpected message: %#v", msg)
	}
}

func TestReceiveTimeoutZeroDisablesDeadline(t *testing.T) {
	server := listenTestUDP(t)
	go func() {
		buffer := make([]byte, 1024)
		_, peer, err := server.ReadFromUDP(buffer)
		if err != nil {
			return
		}
		time.Sleep(100 * time.Millisecond)
		_, _ = server.WriteToUDP([]byte("\xff\xff\xff\xffprint ok\x00"), peer)
	}()

	client := newTestClient(t, server.LocalAddr().String())
	client.SetReceiveTimeout(0)
	if err := client.Send("status"); err != nil {
		t.Fatalf("Send: %v", err)
	}

	msg, err := client.Receive()
	if err != nil {
		t.Fatalf("Receive with zero timeout: %v", err)
	}
	if msg.Name != "print" || string(msg.Data) != "ok" {
		t.Fatalf("unexpected message: %#v", msg)
	}
}
