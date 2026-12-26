ALLGOHERE := $(wildcard *.go)

../far2l-smoke: $(ALLGOHERE) go.mod go.sum
	echo PREPARE: downloading modules
	go mod download
	echo PREPARE: building
	go build -mod=readonly -o ../far2l-smoke
	echo PREPARE: done
	
clean:
	rm -f ../far2l-smoke
