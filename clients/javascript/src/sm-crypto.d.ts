declare module 'sm-crypto' {
  export const sm2: {
    generateKeyPairHex(): { publicKey: string; privateKey: string };
    compressPublicKeyHex(publicKey: string): string;
    comparePublicKeyHex(publicKey1: string, publicKey2: string): boolean;
    verifyPublicKey(publicKey: string): boolean;
    doSignature(
      msg: string,
      privateKey: string,
      options?: {
        pointPool?: Array<{ x: string; y: string }>;
        der?: boolean;
        hash?: boolean;
        publicKey?: string;
        userId?: string;
        rand?: string;
      },
    ): string;
    doVerifySignature(
      msg: string,
      sigHex: string,
      publicKey: string,
      options?: { der?: boolean; hash?: boolean; userId?: string },
    ): boolean;
    doEncrypt(msg: string, publicKey: string, cipherMode?: 0 | 1): string;
    doDecrypt(encryptData: string, privateKey: string, cipherMode?: 0 | 1, options?: { output?: 'string' | 'array' }): string | number[];
    getPoint(): { x: string; y: string };
  };
  export const sm3: {
    digest(msg: string | number[], option?: { msgEncoding?: string; output: 'hex' | 'array' }): string | number[];
  };
  export const sm4: {
    encrypt(data: string | number[], key: string, options?: { mode?: 'cbc' | 'ctr' | 'gcm'; iv?: string; output: 'hex' | 'array' }): string | number[];
    decrypt(data: string | number[], key: string, options?: { mode?: 'cbc' | 'ctr' | 'gcm'; iv?: string; output: 'hex' | 'array' }): string | number[];
  };
}
