package gateway

import (
	"crypto/rand"
	"crypto/sm2"
	"crypto/sm3"
	"crypto/sm4"
	"encoding/hex"
	"fmt"
	"math/big"
)

// GMStdSign calculates SM2 signature in GM standard mode
// userId: typically "1234567812345678" (default)
// privateKey: SM2 private key in hex
// message: data to sign
func GMStdSign(privateKey, message, userId string) (string, error) {
	if userId == "" {
		userId = "1234567812345678"
	}

	// Decode private key from hex
	d, ok := new(big.Int).SetString(privateKey, 16)
	if !ok {
		return "", fmt.Errorf("invalid private key hex")
	}

	// Create SM2 key
	key := &sm2.PrivateKey{
		D: d,
	}

	// Hash userId + public key to get za
	za, err := sm3.Hash([]byte(userId + hex.EncodeToString(key.PublicKey.X.Bytes()) + hex.EncodeToString(key.PublicKey.Y.Bytes())), nil)
	if err != nil {
		return "", err
	}

	// Hash za + message
	e, err := sm3.Hash(za, []byte(message))
	if err != nil {
		return "", err
	}

	entla := make([]byte, 2)
	entla[0] = byte(len(userId) * 8 >> 8)
	entla[1] = byte(len(userId) * 8)

	// Sign using sm2.SignASN1 (GM style)
	sig, err := sm2.SignASN1(key, e)
	if err != nil {
		return "", err
	}

	return hex.EncodeToString(sig), nil
}

// GenerateRandomBytes generates n random bytes
func GenerateRandomBytes(n int) ([]byte, error) {
	b := make([]byte, n)
	_, err := rand.Read(b)
	return b, err
}
