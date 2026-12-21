import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import {
  createUserWithEmailAndPassword,
  onAuthStateChanged,
  signInWithEmailAndPassword,
  signInWithPopup,
  signOut,
} from "firebase/auth";
import { auth, googleProvider, isFirebaseConfigured } from "../config/firebase";
import { api } from "../services/api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [firebaseUser, setFirebaseUser] = useState(null);
  const [profile, setProfile] = useState(null);
  const [loading, setLoading] = useState(true);
  const suppressAutoSyncRef = useRef(false);

  const syncProfile = useCallback(async (user, extraName = "") => {
    if (!user) {
      setProfile(null);
      return null;
    }
    const idToken = await user.getIdToken();
    const res = await api.verifyToken(idToken, extraName || user.displayName || "");
    setProfile(res.user);
    return res.user;
  }, []);

  useEffect(() => {
    if (!isFirebaseConfigured || !auth) {
      setLoading(false);
      return undefined;
    }

    const unsubscribe = onAuthStateChanged(auth, async (user) => {
      setFirebaseUser(user);
      if (suppressAutoSyncRef.current) {
        setLoading(false);
        return;
      }
      if (user) {
        try {
          const token = await user.getIdToken();
          const me = await api.getMe(token);
          setProfile(me);
        } catch {
          setProfile({
            firebase_uid: user.uid,
            email: user.email || "",
            role: "student",
            name: user.displayName || user.email || "User",
            mobile: "",
          });
        }
      } else {
        setProfile(null);
      }
      setLoading(false);
    });

    return unsubscribe;
  }, []);

  const getIdToken = useCallback(async () => {
    if (!firebaseUser) return null;
    return firebaseUser.getIdToken();
  }, [firebaseUser]);

  const loginWithEmail = useCallback(
    async (email, password, expectedRole = null) => {
      if (!auth) throw new Error("Firebase is not configured. Check frontend/.env.");
      const cred = await signInWithEmailAndPassword(auth, email, password);
      const userProfile = await syncProfile(cred.user);
      if (expectedRole && userProfile?.role !== expectedRole) {
        await signOut(auth);
        setFirebaseUser(null);
        setProfile(null);
        throw new Error(
          expectedRole === "teacher"
            ? "This account is registered as a Student. Please use Student Login."
            : "This account is registered as a Teacher. Please use Teacher Login."
        );
      }
      return userProfile;
    },
    [syncProfile]
  );

  const loginWithGoogle = useCallback(
    async (expectedRole = null) => {
      if (!auth || !googleProvider) {
        throw new Error("Firebase is not configured. Check frontend/.env.");
      }
      const cred = await signInWithPopup(auth, googleProvider);
      const userProfile = await syncProfile(cred.user, cred.user.displayName || "");
      if (expectedRole && userProfile?.role !== expectedRole) {
        await signOut(auth);
        setFirebaseUser(null);
        setProfile(null);
        throw new Error(
          expectedRole === "teacher"
            ? "This Google account is registered as a Student. Please use Student Login or register as a Teacher first."
            : "This Google account is registered as a Teacher. Please use Teacher Login."
        );
      }
      return userProfile;
    },
    [syncProfile]
  );

  const signupWithEmail = useCallback(
    async ({ name, mobile, rollNumber = "", email, password }) => {
      if (!auth) throw new Error("Firebase is not configured. Check frontend/.env.");
      suppressAutoSyncRef.current = true;
      try {
        const cred = await createUserWithEmailAndPassword(auth, email, password);
        const idToken = await cred.user.getIdToken();
        const saved = await api.saveProfile(idToken, name, mobile, rollNumber);
        setProfile(saved.user);
        return saved.user;
      } finally {
        suppressAutoSyncRef.current = false;
      }
    },
    []
  );

  const registerTeacherWithEmail = useCallback(
    async ({ name, department = "", institution = "", inviteCode = "", email, password }) => {
      if (!auth) throw new Error("Firebase is not configured. Check frontend/.env.");
      suppressAutoSyncRef.current = true;
      try {
        const cred = await createUserWithEmailAndPassword(auth, email, password);
        const idToken = await cred.user.getIdToken();
        const saved = await api.registerTeacher(idToken, {
          name,
          department,
          institution,
          inviteCode,
        });
        setProfile(saved.user);
        return saved.user;
      } finally {
        suppressAutoSyncRef.current = false;
      }
    },
    []
  );

  const logout = useCallback(async () => {
    if (auth) {
      await signOut(auth);
    }
    setFirebaseUser(null);
    setProfile(null);
  }, []);

  return (
    <AuthContext.Provider
      value={{
        firebaseUser,
        profile,
        loading,
        isFirebaseConfigured,
        getIdToken,
        loginWithEmail,
        loginWithGoogle,
        signupWithEmail,
        registerTeacherWithEmail,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return ctx;
}
