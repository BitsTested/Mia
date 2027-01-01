// Windows per-user bootstrap. The review builder embeds only verified inputs.
package main

import (
	"crypto/sha256"
	"embed"
	"encoding/hex"
	"encoding/json"
	"errors"
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"syscall"
	"unsafe"
)

//go:embed payload/*
var payload embed.FS

const noWindow = 0x08000000

type receipt struct {
	Application string `json:"archive_sha256"`
	Python      string `json:"python_sha256"`
	Setup       string `json:"setup_sha256"`
}

func message(text string, flags uintptr) int {
	box := syscall.NewLazyDLL("user32.dll").NewProc("MessageBoxW")
	body, _ := syscall.UTF16PtrFromString(text)
	title, _ := syscall.UTF16PtrFromString("Project Mia Setup")
	result, _, _ := box.Call(0, uintptr(unsafe.Pointer(body)), uintptr(unsafe.Pointer(title)), flags)
	return int(result)
}

func command(program string, args ...string) *exec.Cmd {
	child := exec.Command(program, args...)
	child.SysProcAttr = &syscall.SysProcAttr{CreationFlags: noWindow}
	return child
}

func extract(name string, directory string, checksum string) error {
	input, err := payload.Open("payload/" + name)
	if err != nil {
		return err
	}
	defer input.Close()
	output, err := os.OpenFile(filepath.Join(directory, name), os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0600)
	if err != nil {
		return err
	}
	digest := sha256.New()
	_, err = io.Copy(io.MultiWriter(output, digest), input)
	closeErr := output.Close()
	if err != nil {
		return err
	}
	if closeErr != nil {
		return closeErr
	}
	if hex.EncodeToString(digest.Sum(nil)) != checksum {
		return errors.New("A bundled installer component did not match its checksum")
	}
	return nil
}

func checkPython(python string) bool {
	return command(python, "-I", "-c",
		"import sys, tkinter; sys.exit(sys.version_info[:2] != (3, 12) or sys.maxsize <= 2**32)").Run() == nil
}

func setup() error {
	local := os.Getenv("LOCALAPPDATA")
	if !filepath.IsAbs(local) {
		return errors.New("Windows did not supply a local application data directory")
	}
	managed := filepath.Join(local, "Project MIA", "Python312")
	directory, err := os.MkdirTemp("", "mia-setup-")
	if err != nil {
		return err
	}
	defer os.RemoveAll(directory)
	data, err := payload.ReadFile("payload/installation-receipt.json")
	if err != nil {
		return err
	}
	var metadata receipt
	if err = json.Unmarshal(data, &metadata); err != nil {
		return err
	}
	if err = os.WriteFile(filepath.Join(directory, "installation-receipt.json"), data, 0600); err != nil {
		return err
	}
	for name, checksum := range map[string]string{"application.zip": metadata.Application, "launcher.zip": metadata.Setup} {
		if err = extract(name, directory, checksum); err != nil {
			return err
		}
	}
	python := filepath.Join(managed, "python.exe")
	if !checkPython(python) {
		if launcher, e := exec.LookPath("py.exe"); e == nil {
			out, e := command(launcher, "-3.12", "-I", "-c", "import sys; print(sys.executable)").Output()
			existing := strings.TrimSpace(string(out))
			if e == nil && filepath.IsAbs(existing) && checkPython(existing) {
				python = existing
			}
		}
	}
	if !checkPython(python) {
		if err := extract("python-setup.exe", directory, metadata.Python); err != nil {
			return err
		}
		err := command(filepath.Join(directory, "python-setup.exe"), "/passive", "InstallAllUsers=0",
			"TargetDir="+managed, "Include_launcher=0", "AssociateFiles=0", "Shortcuts=0",
			"PrependPath=0", "Include_test=0").Run()
		if err != nil || !checkPython(python) {
			return errors.New("The verified Python 3.12 environment could not be prepared")
		}
	}
	pythonw := filepath.Join(filepath.Dir(python), "pythonw.exe")
	return command(pythonw, "-I", filepath.Join(directory, "launcher.zip"),
		filepath.Join(directory, "application.zip"), filepath.Join(directory, "installation-receipt.json")).Run()
}

func main() {
	if message("Install Project Mia for your Windows account? Setup downloads the verified local AI and speech components and reuses compatible data already on this device.", 0x00000024) != 6 {
		return
	}
	if err := setup(); err != nil {
		message("Setup did not complete. "+err.Error(), 0x00000010)
		os.Exit(1)
	}
}
