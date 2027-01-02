package ms275e

import "errors"

type Params struct{ ID string }

func DefaultParams() Params { return Params{Version} }
func DecodeParams(data []byte) (Params, error) {
	if string(data) != "{}" && len(data) > 0 && string(data) != "null" {
		return Params{}, errors.New("MS275E 使用锁定参数")
	}
	return DefaultParams(), nil
}
