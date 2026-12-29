// This file was created by ui2walk and may be regenerated.
// DO NOT EDIT OR YOUR MODIFICATIONS WILL BE LOST!

//go:build windows
// +build windows

package windows

import (
	"github.com/lxn/walk"
)

type connectDialogUI struct {
	label        *walk.Label
	rconAddress  *walk.LineEdit
	label_2      *walk.Label
	rconPassword *walk.LineEdit
	cancel       *walk.PushButton
	ok           *walk.PushButton
}

func (w *connectDialog) init(owner walk.Form) (err error) {
	if w.Dialog, err = walk.NewDialog(owner); err != nil {
		return err
	}

	succeeded := false
	defer func() {
		if !succeeded {
			w.Dispose()
		}
	}()

	var font *walk.Font
	if font == nil {
		font = nil
	}

	w.SetName("connectDialog")
	if err := w.SetClientSize(walk.Size{400, 90}); err != nil {
		return err
	}
	if err := w.SetTitle(`Connect to...`); err != nil {
		return err
	}
	gridLayout := walk.NewGridLayout()
	if err := w.SetLayout(gridLayout); err != nil {
		return err
	}
	if err := gridLayout.SetMargins(walk.Margins{9, 9, 9, 9}); err != nil {
		return err
	}
	if err := gridLayout.SetSpacing(6); err != nil {
		return err
	}

	// label
	if w.ui.label, err = walk.NewLabel(w); err != nil {
		return err
	}
	w.ui.label.SetName("label")
	if err := w.ui.label.SetText(`Address (IP:Port):`); err != nil {
		return err
	}
	if err := gridLayout.SetRange(w.ui.label, walk.Rectangle{0, 0, 1, 1}); err != nil {
		return err
	}

	// rconAddress
	if w.ui.rconAddress, err = walk.NewLineEdit(w); err != nil {
		return err
	}
	w.ui.rconAddress.SetName("rconAddress")
	if err := gridLayout.SetRange(w.ui.rconAddress, walk.Rectangle{1, 0, 3, 1}); err != nil {
		return err
	}

	// label_2
	if w.ui.label_2, err = walk.NewLabel(w); err != nil {
		return err
	}
	w.ui.label_2.SetName("label_2")
	if err := w.ui.label_2.SetText(`Password:`); err != nil {
		return err
	}
	if err := gridLayout.SetRange(w.ui.label_2, walk.Rectangle{0, 1, 1, 1}); err != nil {
		return err
	}

	// rconPassword
	if w.ui.rconPassword, err = walk.NewLineEdit(w); err != nil {
		return err
	}
	w.ui.rconPassword.SetName("rconPassword")
	w.ui.rconPassword.SetPasswordMode(true)
	if err := gridLayout.SetRange(w.ui.rconPassword, walk.Rectangle{1, 1, 3, 1}); err != nil {
		return err
	}

	// cancel
	if w.ui.cancel, err = walk.NewPushButton(w); err != nil {
		return err
	}
	w.ui.cancel.SetName("cancel")
	if err := w.ui.cancel.SetText(`Cancel`); err != nil {
		return err
	}
	if err := gridLayout.SetRange(w.ui.cancel, walk.Rectangle{2, 2, 1, 1}); err != nil {
		return err
	}

	// ok
	if w.ui.ok, err = walk.NewPushButton(w); err != nil {
		return err
	}
	w.ui.ok.SetName("ok")
	if err := w.ui.ok.SetText(`OK`); err != nil {
		return err
	}
	if err := gridLayout.SetRange(w.ui.ok, walk.Rectangle{3, 2, 1, 1}); err != nil {
		return err
	}

	// Tab order

	succeeded = true

	return nil
}
