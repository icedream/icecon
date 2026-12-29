GO ?= go
DIST := dist

.PHONY: all dist generate clean

all: dist

generate:
	$(GO) generate ./...

dist: \
	$(DIST)/icecon-linux-amd64 \
	$(DIST)/icecon-linux-386 \
	$(DIST)/icecon-linux-arm \
	$(DIST)/icecon-windows-amd64.exe \
	$(DIST)/icecon-windows-386.exe

$(DIST)/icecon-linux-amd64: generate
	@mkdir -p $(DIST)
	CGO_ENABLED=0 GOOS=linux GOARCH=amd64 $(GO) build -trimpath -ldflags='-s -w' -o $@ ./cmd/icecon

$(DIST)/icecon-linux-386: generate
	@mkdir -p $(DIST)
	CGO_ENABLED=0 GOOS=linux GOARCH=386 $(GO) build -trimpath -ldflags='-s -w' -o $@ ./cmd/icecon

$(DIST)/icecon-linux-arm: generate
	@mkdir -p $(DIST)
	CGO_ENABLED=0 GOOS=linux GOARCH=arm GOARM=5 $(GO) build -trimpath -ldflags='-s -w' -o $@ ./cmd/icecon

$(DIST)/icecon-windows-amd64.exe: generate
	@mkdir -p $(DIST)
	CGO_ENABLED=0 GOOS=windows GOARCH=amd64 $(GO) build -trimpath -ldflags='-s -w' -o $@ ./cmd/icecon

$(DIST)/icecon-windows-386.exe: generate
	@mkdir -p $(DIST)
	CGO_ENABLED=0 GOOS=windows GOARCH=386 $(GO) build -trimpath -ldflags='-s -w' -o $@ ./cmd/icecon

clean:
	rm -rf $(DIST)
