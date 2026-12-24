import { useEffect, useRef, useState, type ChangeEvent } from 'react'
import { Camera, Check, Chrome, Crown, Pencil, Trash2, X } from 'lucide-react'
import profilePng from './assets/profile.png'
import { IconButton, Modal } from './ui'

export type Profile = { name: string; image: string }
const key = 'qbot:profile'
const blank = { name: '', image: '' }
// This is client-side browser compatibility gating, not user authentication.
function isChrome() {
  const ua = navigator.userAgent
  const brands = (navigator as Navigator & { userAgentData?: { brands: { brand: string }[] } }).userAgentData
    ?.brands
  const other =
    /Edg(?:e|A|iOS)?\/|OPR\/|Opera|SamsungBrowser|YaBrowser|Firefox|FxiOS|DuckDuckGo|Vivaldi|Brave|UCBrowser|HeadlessFirefox|; wv\)/i
  if (other.test(ua) || 'brave' in navigator) return false
  if (brands?.some(({ brand }) => /Edge|Opera|Brave|Samsung|Vivaldi/i.test(brand))) return false
  return /(?:Chrome|CriOS)\//.test(ua)
}
const canEdit = isChrome()
function readProfile(): Profile {
  if (!canEdit) return blank
  try {
    const saved = JSON.parse(localStorage.getItem(key) || '{}')
    return {
      name: typeof saved?.name === 'string' ? saved.name.slice(0, 32) : '',
      image:
        typeof saved?.image === 'string' && saved.image.startsWith('data:image/png;base64,')
          ? saved.image
          : '',
    }
  } catch {
    return blank
  }
}
function persistent() {
  try {
    localStorage.setItem('qbot:probe', '1')
    localStorage.removeItem('qbot:probe')
    return true
  } catch {
    return false
  }
}
export function useProfile() {
  const [profile, setProfile] = useState(readProfile)
  useEffect(() => {
    const handle = (e: StorageEvent) => {
      if (e.key === key || !e.key) setProfile(readProfile())
    }
    window.addEventListener('storage', handle)
    return () => window.removeEventListener('storage', handle)
  }, [])
  return {
    profile,
    saveProfile: (next: Profile, saveLocally: boolean) => {
      if (!canEdit) return false
      if (saveLocally) {
        try {
          localStorage.setItem(key, JSON.stringify(next))
        } catch {
          return false
        }
      }
      setProfile(next)
      return true
    },
  }
}

export function ProfileButton({
  profile,
  open,
  drawer = false,
}: {
  profile: Profile
  open: () => void
  drawer?: boolean
}) {
  return (
    <button
      type="button"
      className={`profile-button ${drawer ? 'drawer-user' : 'account-part account-holder'}`}
      aria-label={canEdit ? 'Edit profile' : 'View profile'}
      aria-haspopup="dialog"
      onClick={open}
    >
      <span className="profile-icon">
        <img src={profile.image || profilePng} alt="Profile" />
        {canEdit && (
          <span>
            <Pencil size={11} />
          </span>
        )}
      </span>
      <span className="holder-id">
        <span className="sub-label">Account</span>
        <strong title={profile.name || 'Profile'}>{profile.name || 'Profile'}</strong>
        <span className="tier">
          <Crown size={13} />
          Pro Trader
        </span>
      </span>
    </button>
  )
}

async function prepareImage(file: File) {
  if (!['image/png', 'image/jpeg', 'image/webp'].includes(file.type))
    throw Error('Choose a PNG, JPG or WebP image.')
  if (file.size > 5 * 1024 * 1024) throw Error('Choose an image smaller than 5 MB.')
  const img = new Image()
  const url = URL.createObjectURL(file)
  try {
    img.src = url
    await img.decode()
    const side = Math.min(img.naturalHeight, img.naturalWidth)
    const canvas = document.createElement('canvas')
    canvas.width = canvas.height = 192
    const ctx = canvas.getContext('2d')!
    ctx.imageSmoothingQuality = 'high'
    ctx.drawImage(
      img,
      (img.naturalWidth - side) / 2,
      (img.naturalHeight - side) / 2,
      side,
      side,
      0,
      0,
      192,
      192,
    )
    return canvas.toDataURL('image/png')
  } catch {
    throw Error('This image could not be opened. Please choose another.')
  } finally {
    URL.revokeObjectURL(url)
  }
}

export function ProfileEditor({
  profile,
  saveProfile,
  close,
}: ReturnType<typeof useProfile> & { close: () => void }) {
  const [name, setName] = useState(profile.name)
  const [image, setImage] = useState(profile.image)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [kept] = useState(() => canEdit && persistent())
  const input = useRef<HTMLInputElement>(null)
  // Save locally from a button: no HTML form submission, even in offline viewers.
  const submit = () => {
    if (!canEdit || busy) return
    const clean = name.trim().replace(/\s+/g, ' ')
    if (!clean) {
      setError('Enter a profile name.')
      return
    }
    if (!saveProfile({ name: clean, image }, kept)) {
      setError('Chrome could not save your changes. Check the available storage.')
      return
    }
    close()
  }
  const upload = async (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return
    e.target.value = ''
    setError('')
    setBusy(true)
    try {
      setImage(await prepareImage(file))
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(false)
    }
  }
  return (
    <Modal className="profile-modal" name={canEdit ? 'Edit profile' : 'Profile'} close={close}>
      <div className="profile-form" role={canEdit ? 'form' : undefined} aria-label="Profile settings">
        <div className="modal-heading">
          <h2>{canEdit ? 'Edit profile' : 'Profile'}</h2>
          <IconButton label="Close profile" onClick={close}>
            <X />
          </IconButton>
        </div>
        <div className="profile-body">
          <div className="photo-row">
            <img className="profile-preview" src={image || profilePng} alt="Profile photo" />
            {canEdit && (
              <div>
                <input
                  ref={input}
                  type="file"
                  hidden
                  accept="image/png,image/jpeg,image/webp"
                  aria-label="Upload profile picture"
                  onChange={upload}
                />
                <button
                  className="text-action"
                  type="button"
                  disabled={busy}
                  onClick={() => input.current?.click()}
                >
                  <Camera size={17} /> {busy ? 'Opening…' : 'Change photo'}
                </button>
                {image ? (
                  <button disabled={busy} className="remove-photo" type="button" onClick={() => setImage('')}>
                    <Trash2 size={14} />
                    Remove photo
                  </button>
                ) : (
                  <small>PNG, JPG or WebP · up to 5 MB</small>
                )}
              </div>
            )}
          </div>
          {canEdit && (
            <label className="profile-field">
              <span>
                Profile name <small>{name.length}/32</small>
              </span>
              <input
                type="text"
                name="displayName"
                aria-label="Profile name"
                autoComplete="off"
                placeholder="Enter your name"
                value={name}
                maxLength={32}
                enterKeyHint="done"
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && !e.nativeEvent.isComposing) {
                    e.preventDefault()
                    submit()
                  }
                }}
                onChange={(e) => {
                  setName(e.target.value)
                  setError('')
                }}
              />
            </label>
          )}
          {error && (
            <p className="negative" role="alert">
              {error}
            </p>
          )}
          <p className="storage-note">
            <Chrome size={18} />
            {!canEdit
              ? 'Open Q bot in Google Chrome to edit your profile.'
              : kept
                ? 'Your profile stays in this Chrome browser on this device.'
                : 'This preview allows temporary edits only. Open the downloaded file in Chrome to keep your changes.'}
          </p>
          {canEdit ? (
            <div className="form-actions">
              <button className="secondary-btn" type="button" onClick={close}>
                Cancel
              </button>
              <button disabled={busy} type="button" onClick={submit} className="primary-btn">
                <Check size={16} />
                Save changes
              </button>
            </div>
          ) : (
            <button className="primary-btn" type="button" onClick={close}>
              Got it
            </button>
          )}
        </div>
      </div>
    </Modal>
  )
}
