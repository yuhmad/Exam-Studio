import type { AppEnv, AuthUserProfile } from '../shared/sync-contract';

export interface Env {
  ASSETS: Fetcher;
  DB?: D1Database;
  APP_ENV?: string;
  GOOGLE_CLIENT_ID?: string;
  GOOGLE_CLIENT_SECRET?: string;
  /** Optional explicit callback URL pin (strictly verified against same-origin callback path when set). */
  GOOGLE_REDIRECT_URI?: string;
  PREVIEW_ALLOWED_EMAILS?: string;
  SESSION_TTL_DAYS?: string;
  SESSION_IDLE_DAYS?: string;
  TOMBSTONE_RETENTION_DAYS?: string;
}

export interface SessionRecordInfo {
  readonly tokenHash: string;
  readonly userId: string;
  readonly deviceId: string | null;
  readonly createdAtMs: number;
  readonly lastSeenAtMs: number;
  readonly idleExpiresAtMs: number;
  readonly expiresAtMs: number;
}

export interface AuthenticatedSession {
  readonly user: AuthUserProfile;
  readonly session: SessionRecordInfo;
  /** Present when sliding rotation minted a fresh opaque session token. */
  readonly setCookieHeader?: string;
}

export interface VerifiedGoogleIdentity {
  readonly sub: string;
  readonly email: string;
  readonly emailVerified: boolean;
  readonly displayName: string | null;
  readonly avatarUrl: string | null;
}

export interface OidcExchangeInput {
  readonly code: string;
  readonly codeVerifier: string;
  readonly expectedNonce: string;
  readonly redirectUri: string;
  readonly clientId: string;
  readonly clientSecret: string;
  readonly state: string;
  /** Original callback query string so RFC 9207 `iss` and `oauth4webapi` validation see exact params. */
  readonly rawCallbackSearchParams?: URLSearchParams;
}

export interface OidcProviderAdapter {
  buildAuthorizationUrl(params: {
    clientId: string;
    redirectUri: string;
    state: string;
    nonce: string;
    codeChallenge: string;
  }): Promise<string> | string;
  exchangeAndVerifyCode(input: OidcExchangeInput): Promise<VerifiedGoogleIdentity>;
}

export interface WorkerDeps {
  readonly oidc?: OidcProviderAdapter;
  readonly now?: () => number;
}

export type ResolvedAppEnv = AppEnv;
