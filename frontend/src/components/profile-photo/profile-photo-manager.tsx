"use client";

import Cropper, { Area } from "react-easy-crop";
import { ChangeEvent, DragEvent, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { RefreshCw, SwitchCamera } from "lucide-react";

import { RemovalProgressMeter } from "@/components/profile-photo/removal-progress-meter";

import { ActionNotices, PageNotice } from "@/components/ui/list-page-chrome";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Modal } from "@/components/ui/modal";
import { API_URL } from "@/lib/api";
import { getToken } from "@/lib/auth";
import {
  attachCameraPreview,
  canOfferCameraSwitch,
  isCameraDenied,
  listVideoInputs,
  openCamera,
  stopMediaStream,
  switchCamera,
  type CameraFacing,
} from "@/lib/camera-capture";
import "react-easy-crop/react-easy-crop.css";

import { abortModelDownloads, BackgroundFetchError, prefetchBackgroundModel } from "@/lib/background-model-cache";
import { canvasReadbackIsStable } from "@/lib/removal-shields";
import { removalMaskFromSearch } from "@/lib/modnet-mask";
import { checkFaceOnCanvas, checkFaceOnCrop } from "@/lib/face-landmarker";
import {
  FACE_BLUR_MIN,
  FACE_CHECK_DEBOUNCE_MS,
  LIVE_FACE_INTERVAL_MS,
  LIVE_FACE_LONG_SIDE,
  progressBarPercent as faceProgressBarPercent,
  type FaceCheckOutcome,
  type FaceCheckProgress,
  type FaceGuideReason,
  type FaceHint,
} from "@/lib/face-check";
import { getLicensePhotoBackgroundColor } from "@/lib/license-photo-background";
import { FramingGuide, GuideMark } from "@/components/profile-photo/framing-guide";
import {
  MEMBER_PHOTO_ASPECT,
  MEMBER_PHOTO_HEIGHT,
  MEMBER_PHOTO_WIDTH,
  cameraFraming,
  memberPhotoAspectRatio,
} from "@/lib/member-photo-frame";
import {
  LICENSE_PHOTO_BACKGROUND_DEFAULT,
  compositeCutoutForCard,
  matchCropAspect,
  parseLicensePhotoColor,
  normalizePhotoFile,
  printWindowAfterRemoval,
  rasterForPrintFrame,
  backgroundRemovalPublicPath,
  fitLongSide,
  rasterFromBlob,
  removeProfileBackground,
  type PhotoBackgroundProgress,
  type PhotoRaster,
} from "@/lib/photo-background";

const OUTPUT_WIDTH = MEMBER_PHOTO_WIDTH;
const OUTPUT_HEIGHT = MEMBER_PHOTO_HEIGHT;
const DISPLAY_PREVIEW_WIDTH = 160;
const DISPLAY_PREVIEW_HEIGHT = 200;

export type ProfilePhotoUploadPayload = {
  processedImage: File;
  originalImage?: File;
  photoEditMetadata?: Record<string, unknown>;
  photoConsentConfirmed: boolean;
};

type ProfilePhotoManagerLabels = {
  sectionTitle: string;
  sectionSubtitle: string;
  changeButton: string;
  removeButton: string;
  downloadButton: string;
  modalTitle: string;
  modalDescription: string;
  dragDropLabel: string;
  selectFileButton: string;
  cameraButton: string;
  cameraCaptureButton?: string;
  cameraCancelButton?: string;
  cameraStarting?: string;
  cameraUnavailable?: string;
  cameraPermissionDenied?: string;
  cameraStartError?: string;
  cameraSwitchButton?: string;
  cameraSwitchError?: string;
  zoomLabel: string;
  backgroundColorLabel: string;
  removeBackgroundButton: string;
  removeBackgroundBusy: string;
  removeBackgroundDownload: string;
  removeBackgroundPrepare: string;
  removeBackgroundPerson: string;
  removeBackgroundEdges: string;
  removeBackgroundColour: string;
  removeBackgroundFailed: string;
  removeBackgroundRetry: string;
  removeBackgroundWeak: string;
  removeBackgroundRetrying: string;
  removeBackgroundOffline: string;
  removeBackgroundShields: string;
  removeBackgroundFallback: string;
  removeBackgroundServer: string;
  removeBackgroundServerFallback: string;
  removalServer: string;
  removalLocal: string;
  removalServerStatus: string;
  removalLocalStatus: string;
  removalEngineGroup: string;
  faceCheckDownload: string;
  faceCheckPrepare: string;
  faceCheckFind: string;
  faceCheckLight: string;
  faceCheckPass: string;
  faceCheckNone: string;
  faceCheckMany: string;
  faceCheckPose: string;
  faceCheckSize: string;
  faceCheckDark: string;
  faceCheckBright: string;
  faceCheckBlur: string;
  faceCheckSkipped: string;
  faceGuideReady: string;
  faceGuideNone: string;
  faceGuideMany: string;
  faceGuideTurn: string;
  faceGuideTilt: string;
  faceGuideChin: string;
  faceGuideCloser: string;
  faceGuideFurther: string;
  faceGuideCentre: string;
  faceGuideDark: string;
  faceGuideBright: string;
  faceGuideOff: string;
  consentLabel: string;
  saveButton: string;
  saveBusy: string;
  cancelButton: string;
  previewTitle: string;
  currentPhotoAlt: string;
  emptyPhotoLabel: string;
  removeBackgroundUnsupported: string;
};

type ProfilePhotoManagerProps = {
  imageUrl?: string | null;
  thumbnailUrl?: string | null;
  labels: ProfilePhotoManagerLabels;
  onSave?: (input: ProfilePhotoUploadPayload) => Promise<void>;
  onDelete?: () => Promise<void>;
  onDownload?: () => Promise<void>;
  onEdit?: () => void;
  readOnly?: boolean;
  isPageEditor?: boolean;
  onCancelEditor?: () => void;
  /** Increment to scroll the editor into view and open the file picker. */
  openPickerRequest?: number;
  /** Rear camera when photographing someone else. Front camera for a self photo. */
  cameraFacing?: CameraFacing;
};

function resolveImageRequestUrl(rawUrl: string): string {
  try {
    return new URL(rawUrl, API_URL).toString();
  } catch {
    return rawUrl;
  }
}

async function fetchAuthenticatedImageBlob(url: string, signal?: AbortSignal): Promise<Blob | null> {
  const token = getToken();
  const response = await fetch(resolveImageRequestUrl(url), {
    method: "GET",
    signal,
    headers: token ? { Authorization: `Token ${token}` } : undefined,
  });
  if (!response.ok) {
    return null;
  }
  return response.blob();
}

function loadImage(source: string): Promise<HTMLImageElement> {
  return new Promise((resolve, reject) => {
    const image = new Image();
    image.onload = () => resolve(image);
    image.onerror = () => reject(new Error("Unable to load image for processing."));
    image.src = source;
  });
}

function fileFromRaster(raster: PhotoRaster, backgroundColor: string): Promise<File> {
  const canvas = document.createElement("canvas");
  canvas.width = raster.width;
  canvas.height = raster.height;
  const context = canvas.getContext("2d");
  if (!context) {
    throw new Error("Unable to initialize image canvas.");
  }
  const pixels = document.createElement("canvas");
  pixels.width = raster.width;
  pixels.height = raster.height;
  const pixelContext = pixels.getContext("2d");
  if (!pixelContext) {
    throw new Error("Unable to initialize image canvas.");
  }
  const image = pixelContext.createImageData(raster.width, raster.height);
  const composited = new Uint8ClampedArray(raster.data);
  compositeCutoutForCard(composited, raster.width, raster.height, parseLicensePhotoColor(backgroundColor));
  image.data.set(composited);
  pixelContext.putImageData(image, 0, 0);
  context.drawImage(pixels, 0, 0);
  return new Promise((resolve, reject) => {
    canvas.toBlob(
      (blob) => {
        if (!blob) {
          reject(new Error("Unable to create cropped image output."));
          return;
        }
        resolve(new File([blob], `profile-picture-${Date.now()}.jpg`, { type: "image/jpeg" }));
      },
      "image/jpeg",
      0.92,
    );
  });
}

async function renderPrintReadyImage(
  imageSource: string,
  cropArea: Area,
  backgroundColor: string,
  frameWidth = OUTPUT_WIDTH,
  frameHeight = OUTPUT_HEIGHT,
): Promise<File> {
  try {
    const response = await fetch(imageSource);
    if (response.ok) {
      const oriented = await rasterFromBlob(await response.blob());
      const printed = rasterForPrintFrame(oriented, cropArea, frameWidth, frameHeight);
      return fileFromRaster(printed, backgroundColor);
    }
  } catch {
    // The canvas path below still refuses to stretch a crop into the print frame.
  }

  const image = await loadImage(imageSource);
  const canvas = document.createElement("canvas");
  canvas.width = frameWidth;
  canvas.height = frameHeight;
  const context = canvas.getContext("2d");
  if (!context) {
    throw new Error("Unable to initialize image canvas.");
  }

  const imageWidth = image.naturalWidth || image.width;
  const imageHeight = image.naturalHeight || image.height;
  const x0 = Math.max(0, Math.min(cropArea.x, Math.max(0, imageWidth - 1)));
  const y0 = Math.max(0, Math.min(cropArea.y, Math.max(0, imageHeight - 1)));
  const x1 = Math.max(x0 + 1, Math.min(imageWidth, cropArea.x + cropArea.width));
  const y1 = Math.max(y0 + 1, Math.min(imageHeight, cropArea.y + cropArea.height));
  const matched = matchCropAspect(
    { x: x0, y: y0, width: x1 - x0, height: y1 - y0 },
    frameWidth / frameHeight,
  );
  const layer = document.createElement("canvas");
  layer.width = frameWidth;
  layer.height = frameHeight;
  const layerContext = layer.getContext("2d");
  if (!layerContext) {
    throw new Error("Unable to initialize image canvas.");
  }
  layerContext.drawImage(
    image,
    matched.x,
    matched.y,
    matched.width,
    matched.height,
    0,
    0,
    frameWidth,
    frameHeight,
  );
  try {
    const drawn = layerContext.getImageData(0, 0, frameWidth, frameHeight);
    compositeCutoutForCard(drawn.data, frameWidth, frameHeight, parseLicensePhotoColor(backgroundColor));
    context.putImageData(drawn, 0, 0);
  } catch {
    context.fillStyle = backgroundColor;
    context.fillRect(0, 0, frameWidth, frameHeight);
    context.drawImage(layer, 0, 0);
  }

  const outputBlob = await new Promise<Blob>((resolve, reject) => {
    canvas.toBlob(
      (blob) => {
        if (!blob) {
          reject(new Error("Unable to create cropped image output."));
          return;
        }
        resolve(blob);
      },
      "image/jpeg",
      0.92
    );
  });

  return new File([outputBlob], `profile-picture-${Date.now()}.jpg`, {
    type: "image/jpeg",
  });
}

export function ProfilePhotoManager({
  imageUrl,
  thumbnailUrl,
  labels,
  onSave,
  onDelete,
  onDownload,
  onEdit,
  readOnly = false,
  isPageEditor = false,
  onCancelEditor,
  cameraFacing = "environment",
  openPickerRequest = 0,
}: ProfilePhotoManagerProps) {
  const [isOpen, setIsOpen] = useState(false);
  const [isDragging, setIsDragging] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [isRemovingBackground, setIsRemovingBackground] = useState(false);
  const [removalProgress, setRemovalProgress] = useState<PhotoBackgroundProgress | null>(null);
  const [removalProblem, setRemovalProblem] = useState<
    "network" | "processing" | "offline" | "retrying" | "shields" | "fallback" | "server-fallback" | null
  >(null);
  const [prefetchPercent, setPrefetchPercent] = useState<number | null>(null);
  const [faceOutcome, setFaceOutcome] = useState<FaceCheckOutcome | null>(null);
  const [faceProgress, setFaceProgress] = useState<FaceCheckProgress | null>(null);
  const faceRequestRef = useRef(0);
  const sourceBlurRef = useRef<number | null>(null);
  const [isDeleting, setIsDeleting] = useState(false);
  const [consentConfirmed, setConsentConfirmed] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const [originalFile, setOriginalFile] = useState<File | null>(null);
  const [workingFile, setWorkingFile] = useState<File | null>(null);
  const [workingImageUrl, setWorkingImageUrl] = useState<string | null>(null);
  const [previewImageUrl, setPreviewImageUrl] = useState<string | null>(null);
  const [storedPhotoPreviewUrl, setStoredPhotoPreviewUrl] = useState<string | null>(null);
  const [backgroundColor, setBackgroundColor] = useState(LICENSE_PHOTO_BACKGROUND_DEFAULT);
  const backgroundColorRef = useRef(LICENSE_PHOTO_BACKGROUND_DEFAULT);
  const [backgroundRemoved, setBackgroundRemoved] = useState(false);
  const [removeBackground, setRemoveBackground] = useState(true);
  const [removalEngine, setRemovalEngine] = useState<"server" | "local" | null>(null);
  const [removalPrintCrop, setRemovalPrintCrop] = useState<Area | null>(null);

  const [crop, setCrop] = useState({ x: 0, y: 0 });
  const [zoom, setZoom] = useState(1);
  const [croppedAreaPixels, setCroppedAreaPixels] = useState<Area | null>(null);
  const [guideSize, setGuideSize] = useState<{ width: number; height: number } | null>(null);
  const [liveGuide, setLiveGuide] = useState<FaceGuideReason | null>(null);
  const [liveFrame, setLiveFrame] = useState<{ left: number; top: number; width: number; height: number } | null>(null);
  const [previewFacing, setPreviewFacing] = useState<CameraFacing>(cameraFacing);
  const [isCameraOpen, setIsCameraOpen] = useState(false);
  const [isStartingCamera, setIsStartingCamera] = useState(false);
  const [canSwitchCamera, setCanSwitchCamera] = useState(false);
  const [cameraGeneration, setCameraGeneration] = useState(0);

  const handleCropComplete = useCallback((_area: Area, pixels: Area) => {
    setCroppedAreaPixels(pixels);
  }, []);

  const stopCamera = useCallback(() => {
    stopMediaStream(cameraStreamRef.current);
    cameraStreamRef.current = null;
    if (videoRef.current) {
      videoRef.current.srcObject = null;
    }
    setIsCameraOpen(false);
    setIsStartingCamera(false);
    setCanSwitchCamera(false);
  }, []);

  const rootRef = useRef<HTMLElement | null>(null);
  const sourceInputRef = useRef<HTMLInputElement | null>(null);
  const cameraInputRef = useRef<HTMLInputElement | null>(null);
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const previewRef = useRef<HTMLDivElement | null>(null);
  const cameraStreamRef = useRef<MediaStream | null>(null);
  const facingRef = useRef<CameraFacing>(cameraFacing);
  const workingObjectUrlRef = useRef<string | null>(null);
  const hydrateGenerationRef = useRef(0);
  const sourceFileRef = useRef<File | null>(null);
  const sourceGenerationRef = useRef(0);
  const startedGenerationRef = useRef<number | null>(null);
  const removalAttemptRef = useRef(0);
  const previewObjectUrlRef = useRef<string | null>(null);
  const storedPhotoObjectUrlRef = useRef<string | null>(null);

  useEffect(() => {
    return () => {
      stopMediaStream(cameraStreamRef.current);
      cameraStreamRef.current = null;
      if (workingObjectUrlRef.current) {
        URL.revokeObjectURL(workingObjectUrlRef.current);
      }
      if (previewObjectUrlRef.current) {
        URL.revokeObjectURL(previewObjectUrlRef.current);
      }
      if (storedPhotoObjectUrlRef.current) {
        URL.revokeObjectURL(storedPhotoObjectUrlRef.current);
      }
    };
  }, []);

  useEffect(() => {
    if (!isOpen && !isPageEditor) {
      return;
    }
    let cancelled = false;
    getLicensePhotoBackgroundColor()
      .then((color) => {
        if (cancelled) {
          return;
        }
        backgroundColorRef.current = color;
        setBackgroundColor(color);
      })
      .catch(() => {
        if (cancelled) {
          return;
        }
        backgroundColorRef.current = LICENSE_PHOTO_BACKGROUND_DEFAULT;
        setBackgroundColor(LICENSE_PHOTO_BACKGROUND_DEFAULT);
      });
    return () => {
      cancelled = true;
    };
  }, [isOpen, isPageEditor]);

  useEffect(() => {
    if (!openPickerRequest) {
      return;
    }
    if (typeof rootRef.current?.scrollIntoView === "function") {
      rootRef.current.scrollIntoView({ block: "start" });
    }
    sourceInputRef.current?.click();
  }, [openPickerRequest]);

  useEffect(() => {
    if (!isCameraOpen || !videoRef.current || !cameraStreamRef.current) {
      return;
    }
    videoRef.current.srcObject = cameraStreamRef.current;
    void attachCameraPreview(videoRef.current, cameraStreamRef.current).catch(() => {
      setErrorMessage(labels.cameraStartError ?? "Unable to start the camera.");
    });
  }, [cameraGeneration, isCameraOpen, labels.cameraStartError]);

  useEffect(() => {
    const sources = [thumbnailUrl, imageUrl]
      .map((value) => (value ?? "").trim())
      .filter((value) => value.length > 0);

    if (sources.length === 0) {
      if (storedPhotoObjectUrlRef.current) {
        URL.revokeObjectURL(storedPhotoObjectUrlRef.current);
        storedPhotoObjectUrlRef.current = null;
      }
      setStoredPhotoPreviewUrl(null);
      return;
    }

    const controller = new AbortController();
    let isCancelled = false;

    if (storedPhotoObjectUrlRef.current) {
      URL.revokeObjectURL(storedPhotoObjectUrlRef.current);
      storedPhotoObjectUrlRef.current = null;
    }
    setStoredPhotoPreviewUrl(null);

    const loadStoredPhoto = async () => {
      for (const source of sources) {
        try {
          const blob = await fetchAuthenticatedImageBlob(source, controller.signal);
          if (!blob) {
            continue;
          }
          const objectUrl = URL.createObjectURL(blob);
          if (isCancelled) {
            URL.revokeObjectURL(objectUrl);
            return;
          }
          if (storedPhotoObjectUrlRef.current) {
            URL.revokeObjectURL(storedPhotoObjectUrlRef.current);
          }
          storedPhotoObjectUrlRef.current = objectUrl;
          setStoredPhotoPreviewUrl(objectUrl);
          return;
        } catch (error) {
          if (error instanceof DOMException && error.name === "AbortError") {
            return;
          }
        }
      }

      if (isCancelled) {
        return;
      }
      if (storedPhotoObjectUrlRef.current) {
        URL.revokeObjectURL(storedPhotoObjectUrlRef.current);
        storedPhotoObjectUrlRef.current = null;
      }
      setStoredPhotoPreviewUrl(null);
    };

    void loadStoredPhoto();

    return () => {
      isCancelled = true;
      controller.abort();
    };
  }, [imageUrl, thumbnailUrl]);

  const hasStoredPhoto = useMemo(() => Boolean(imageUrl || thumbnailUrl), [imageUrl, thumbnailUrl]);

  const setWorkingPreview = (file: File) => {
    if (workingObjectUrlRef.current) {
      URL.revokeObjectURL(workingObjectUrlRef.current);
    }
    const objectUrl = URL.createObjectURL(file);
    workingObjectUrlRef.current = objectUrl;
    setWorkingImageUrl(objectUrl);
  };

  const setPreviewFromFile = (file: File) => {
    if (previewObjectUrlRef.current) {
      URL.revokeObjectURL(previewObjectUrlRef.current);
    }
    const objectUrl = URL.createObjectURL(file);
    previewObjectUrlRef.current = objectUrl;
    setPreviewImageUrl(objectUrl);
  };

  const resetEditorState = () => {
    setIsDragging(false);
    setIsSaving(false);
    setIsRemovingBackground(false);
    setRemovalProgress(null);
    setRemovalProblem(null);
    setPrefetchPercent(null);
    setFaceOutcome(null);
    setFaceProgress(null);
    sourceBlurRef.current = null;
    setConsentConfirmed(false);
    setErrorMessage(null);
    setOriginalFile(null);
    setWorkingFile(null);
    setWorkingImageUrl(null);
    setPreviewImageUrl(null);
    setBackgroundColor(backgroundColorRef.current);
    setBackgroundRemoved(false);
    setRemoveBackground(true);
    sourceFileRef.current = null;
    sourceGenerationRef.current = 0;
    startedGenerationRef.current = null;
    setRemovalEngine(null);
    setRemovalPrintCrop(null);
    setCrop({ x: 0, y: 0 });
    setZoom(1);
    setCroppedAreaPixels(null);
    stopCamera();
    if (workingObjectUrlRef.current) {
      URL.revokeObjectURL(workingObjectUrlRef.current);
      workingObjectUrlRef.current = null;
    }
    if (previewObjectUrlRef.current) {
      URL.revokeObjectURL(previewObjectUrlRef.current);
      previewObjectUrlRef.current = null;
    }
  };

  const openEditor = () => {
    resetEditorState();
    setIsOpen(true);
  };

  const closeEditor = () => {
    setIsOpen(false);
    resetEditorState();
  };

  const hydrateFile = (file: File, printCrop?: Area | null) => {
    const generation = hydrateGenerationRef.current + 1;
    hydrateGenerationRef.current = generation;
    void normalizePhotoFile(file).then((working) => {
      if (hydrateGenerationRef.current !== generation) {
        return;
      }
      setErrorMessage(null);
      setOriginalFile(file);
      sourceFileRef.current = working;
      sourceGenerationRef.current += 1;
      startedGenerationRef.current = null;
      setIsRemovingBackground(false);
      setRemovalProgress(null);
      setRemovalProblem(null);
      setWorkingFile(working);
      setWorkingPreview(working);
      setBackgroundRemoved(false);
      setRemoveBackground(true);
      setRemovalEngine(null);
      setRemovalPrintCrop(printCrop ?? null);
      sourceBlurRef.current = null;
      setCrop({ x: 0, y: 0 });
      setZoom(1);
      setCroppedAreaPixels(null);
    });
  };

  const handleFileInput = (event: ChangeEvent<HTMLInputElement>) => {
    const nextFile = event.target.files?.[0];
    if (!nextFile) {
      return;
    }
    hydrateFile(nextFile);
  };

  const showCamera = async (stream: MediaStream) => {
    stopMediaStream(cameraStreamRef.current);
    cameraStreamRef.current = stream;
    const inputs = await listVideoInputs();
    setCanSwitchCamera(canOfferCameraSwitch(inputs));
    setPreviewFacing(facingRef.current);
    setIsCameraOpen(true);
    setCameraGeneration((generation) => generation + 1);
  };

  const startCamera = async () => {
    if (!navigator.mediaDevices?.getUserMedia) {
      cameraInputRef.current?.click();
      return;
    }

    setIsStartingCamera(true);
    setErrorMessage(null);
    facingRef.current = cameraFacing;
    try {
      const stream = await openCamera({ facing: cameraFacing });
      await showCamera(stream);
    } catch (error) {
      setErrorMessage(
        isCameraDenied(error)
          ? (labels.cameraPermissionDenied ??
            "Camera access was blocked. Allow camera permission in the browser and try again.")
          : (labels.cameraStartError ?? "Unable to start the camera.")
      );
    } finally {
      setIsStartingCamera(false);
    }
  };

  const flipCamera = async () => {
    const current = cameraStreamRef.current;
    if (!current || isStartingCamera) {
      return;
    }
    setIsStartingCamera(true);
    setErrorMessage(null);
    const previousFacing = facingRef.current;
    try {
      const next = await switchCamera(current, previousFacing);
      facingRef.current = next.facing;
      await showCamera(next.stream);
    } catch (error) {
      try {
        const restored = await openCamera({ facing: previousFacing });
        facingRef.current = previousFacing;
        await showCamera(restored);
      } catch {
        stopCamera();
      }
      setErrorMessage(
        isCameraDenied(error)
          ? (labels.cameraPermissionDenied ??
            "Camera access was blocked. Allow camera permission in the browser and try again.")
          : (labels.cameraSwitchError ??
            "Couldn't switch the camera. Try again, or this phone may only have one camera.")
      );
    } finally {
      setIsStartingCamera(false);
    }
  };

  const capturePhoto = () => {
    const video = videoRef.current;
    if (!video || video.videoWidth === 0 || video.videoHeight === 0) {
      setErrorMessage(labels.cameraStartError ?? "Unable to start the camera.");
      return;
    }

    const canvas = document.createElement("canvas");
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    const context = canvas.getContext("2d");
    if (!context) {
      setErrorMessage(labels.cameraStartError ?? "Unable to start the camera.");
      return;
    }

    const mirror = facingRef.current === "user";
    if (mirror) {
      context.translate(canvas.width, 0);
      context.scale(-1, 1);
    }
    context.drawImage(video, 0, 0, canvas.width, canvas.height);
    const printCrop = cameraFraming(video.videoWidth, video.videoHeight, 1, 1).crop;
    canvas.toBlob(
      (blob) => {
        if (!blob) {
          setErrorMessage(labels.cameraStartError ?? "Unable to start the camera.");
          return;
        }
        const file = new File([blob], `camera-${Date.now()}.png`, { type: "image/png" });
        hydrateFile(file, printCrop);
        stopCamera();
      },
      "image/png"
    );
  };

  const handleDrop = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    setIsDragging(false);
    const droppedFile = event.dataTransfer.files?.[0];
    if (!droppedFile) {
      return;
    }
    hydrateFile(droppedFile);
  };

  useEffect(() => {
    let isCancelled = false;

    async function regeneratePreview() {
      if (!workingImageUrl || !croppedAreaPixels) {
        return;
      }
      try {
        const generated = await renderPrintReadyImage(
          workingImageUrl,
          croppedAreaPixels,
          backgroundColor,
          DISPLAY_PREVIEW_WIDTH,
          DISPLAY_PREVIEW_HEIGHT,
        );
        if (!isCancelled) {
          setPreviewFromFile(generated);
        }
      } catch {
        if (!isCancelled) {
          setErrorMessage(labels.removeBackgroundUnsupported);
        }
      }
    }

    regeneratePreview();
    return () => {
      isCancelled = true;
    };
  }, [backgroundColor, croppedAreaPixels, labels.removeBackgroundUnsupported, workingImageUrl]);

  useEffect(() => {
    if ((!isOpen && !isPageEditor) || !workingImageUrl || !croppedAreaPixels) {
      return;
    }
    const requestId = faceRequestRef.current + 1;
    faceRequestRef.current = requestId;
    const crop = croppedAreaPixels;
    const imageUrl = workingImageUrl;
    const removed = backgroundRemoved;
    setFaceOutcome(null);
    setFaceProgress({ phase: "prepare" });
    const timer = window.setTimeout(() => {
      void checkFaceOnCrop({
        imageUrl,
        crop,
        recordedBlur: removed ? (sourceBlurRef.current ?? FACE_BLUR_MIN) : undefined,
        onProgress: (progress) => {
          if (faceRequestRef.current === requestId) {
            setFaceProgress(progress);
          }
        },
      }).then((outcome) => {
        if (faceRequestRef.current !== requestId) {
          return;
        }
        if (!removed && outcome.status !== "skipped" && typeof outcome.blurVariance === "number") {
          sourceBlurRef.current = outcome.blurVariance;
        }
        setFaceProgress(null);
        setFaceOutcome(outcome);
      });
    }, FACE_CHECK_DEBOUNCE_MS);
    return () => {
      window.clearTimeout(timer);
      faceRequestRef.current += 1;
    };
  }, [backgroundRemoved, croppedAreaPixels, isOpen, isPageEditor, workingImageUrl]);

  useEffect(() => {
    if (!isCameraOpen) {
      return;
    }
    let stopped = false;
    let busy = false;
    let unavailable = false;
    const placeFrame = () => {
      const video = videoRef.current;
      const box = previewRef.current;
      if (!video || !box || video.videoWidth === 0 || video.videoHeight === 0) {
        return null;
      }
      const framing = cameraFraming(
        video.videoWidth,
        video.videoHeight,
        box.clientWidth,
        box.clientHeight,
      );
      setLiveFrame({
        left: framing.guide.x,
        top: framing.guide.y,
        width: framing.guide.width,
        height: framing.guide.height,
      });
      return framing.crop;
    };
    const tick = () => {
      if (stopped || busy || unavailable || document.hidden) {
        return;
      }
      const video = videoRef.current;
      const crop = placeFrame();
      if (!video || !crop) {
        return;
      }
      const fitted = fitLongSide(crop.width, crop.height, LIVE_FACE_LONG_SIDE);
      const canvas = document.createElement("canvas");
      canvas.width = fitted.width;
      canvas.height = fitted.height;
      const context = canvas.getContext("2d", { willReadFrequently: true });
      if (!context) {
        return;
      }
      context.drawImage(video, crop.x, crop.y, crop.width, crop.height, 0, 0, fitted.width, fitted.height);
      busy = true;
      void checkFaceOnCanvas({ canvas, includeBlur: false })
        .then((outcome) => {
          if (stopped) {
            return;
          }
          if (outcome.status === "skipped") {
            unavailable = true;
            setLiveGuide("off");
            return;
          }
          setLiveGuide(outcome.guide ?? (outcome.status === "pass" ? "ready" : "closer"));
        })
        .catch(() => {
          if (!stopped) {
            unavailable = true;
            setLiveGuide("off");
          }
        })
        .finally(() => {
          busy = false;
        });
    };
    const timer = window.setInterval(tick, LIVE_FACE_INTERVAL_MS);
    return () => {
      stopped = true;
      window.clearInterval(timer);
      setLiveGuide(null);
      setLiveFrame(null);
    };
  }, [isCameraOpen]);

  const removalProgressLabel = (progress: PhotoBackgroundProgress): string => {
    if (progress.phase === "download") {
      return labels.removeBackgroundDownload;
    }
    if (progress.phase === "prepare") {
      return labels.removeBackgroundPrepare;
    }
    if (progress.phase === "person") {
      return labels.removeBackgroundPerson;
    }
    if (progress.phase === "server") {
      return labels.removeBackgroundServer;
    }
    if (progress.phase === "edges") {
      return labels.removeBackgroundEdges;
    }
    return labels.removeBackgroundColour;
  };

  const faceHint = (hint: FaceHint): string => {
    if (hint === "none") return labels.faceCheckNone;
    if (hint === "many") return labels.faceCheckMany;
    if (hint === "pose") return labels.faceCheckPose;
    if (hint === "size") return labels.faceCheckSize;
    if (hint === "dark") return labels.faceCheckDark;
    if (hint === "bright") return labels.faceCheckBright;
    return labels.faceCheckBlur;
  };

  const faceProgressLabel = (progress: FaceCheckProgress): string => {
    if (progress.phase === "download") {
      return labels.faceCheckDownload.replaceAll("{percent}", String(progress.percent));
    }
    if (progress.phase === "prepare") return labels.faceCheckPrepare;
    if (progress.phase === "find") return labels.faceCheckFind;
    return labels.faceCheckLight;
  };

  const guideReason = (): FaceGuideReason | null => {
    if (faceProgress || !faceOutcome) return null;
    if (faceOutcome.status === "skipped") return "off";
    if (faceOutcome.guide) return faceOutcome.guide;
    if (faceOutcome.status === "pass") return "ready";
    return null;
  };

  const guideText = (reason: FaceGuideReason): string => {
    if (reason === "ready") return labels.faceGuideReady;
    if (reason === "none") return labels.faceGuideNone;
    if (reason === "many") return labels.faceGuideMany;
    if (reason === "turn") return labels.faceGuideTurn;
    if (reason === "tilt") return labels.faceGuideTilt;
    if (reason === "chin") return labels.faceGuideChin;
    if (reason === "closer") return labels.faceGuideCloser;
    if (reason === "further") return labels.faceGuideFurther;
    if (reason === "centre") return labels.faceGuideCentre;
    if (reason === "dark") return labels.faceGuideDark;
    if (reason === "bright") return labels.faceGuideBright;
    if (reason === "blur") return labels.faceCheckBlur;
    return labels.faceGuideOff;
  };

  const faceMessage = (): string | null => {
    if (faceOutcome?.status === "skipped") return labels.faceCheckSkipped;
    const reason = guideReason();
    if (reason && reason !== "off") return guideText(reason);
    if (faceProgress) return faceProgressLabel(faceProgress);
    if (!faceOutcome) return null;
    if (faceOutcome.status === "pass") return labels.faceCheckPass;
    return faceHint(faceOutcome.hint);
  };

  const faceAllowsSave =
    !faceProgress && (faceOutcome?.status === "pass" || faceOutcome?.status === "skipped");

  const restoreOriginalPhoto = () => {
    removalAttemptRef.current += 1;
    setRemoveBackground(false);
    setIsRemovingBackground(false);
    setRemovalProgress(null);
    setRemovalProblem(null);
    setBackgroundRemoved(false);
    setRemovalEngine(null);
    setRemovalPrintCrop(null);
    const source = sourceFileRef.current;
    if (!source) {
      return;
    }
    setWorkingFile(source);
    setWorkingPreview(source);
    setCrop({ x: 0, y: 0 });
    setZoom(1);
  };

  const handleRemoveBackground = async () => {
    if (!workingFile || !workingImageUrl || !croppedAreaPixels) {
      return;
    }
    abortModelDownloads();
    const attempt = removalAttemptRef.current + 1;
    removalAttemptRef.current = attempt;
    const generation = sourceGenerationRef.current;
    const stillCurrent = () =>
      removalAttemptRef.current === attempt && sourceGenerationRef.current === generation;
    if (typeof navigator !== "undefined" && navigator.onLine === false) {
      setIsRemovingBackground(false);
      setRemovalProgress(null);
      setRemovalProblem("offline");
      setErrorMessage(null);
      return;
    }
    const imageUrl = workingImageUrl;
    const crop = croppedAreaPixels;
    setIsRemovingBackground(true);
    setRemovalProgress({ phase: "prepare" });
    setRemovalProblem(null);
    setErrorMessage(null);
    try {
      const source = await loadImage(imageUrl);
      const printWindow = printWindowAfterRemoval(
        source.naturalWidth || source.width,
        source.naturalHeight || source.height,
        crop,
      );
      let fellBack = false;
      let serverFellBack = false;
      const removedBlob = await removeProfileBackground({
        imageUrl,
        crop,
        attempt,
        mask: removalMaskFromSearch(window.location.search),
        onFallback: () => {
          fellBack = true;
        },
        onServerFallback: () => {
          serverFellBack = true;
        },
        onRetry: () => {
          if (stillCurrent()) {
            setRemovalProblem("retrying");
          }
        },
        onProgress: (progress) => {
          if (stillCurrent()) {
            setRemovalProgress(progress);
          }
        },
      });
      if (!stillCurrent()) {
        return;
      }
      const removedFile = new File([removedBlob], `bg-removed-${Date.now()}.png`, {
        type: "image/png",
      });
      setCroppedAreaPixels(null);
      setRemovalPrintCrop(printWindow);
      setWorkingFile(removedFile);
      setWorkingPreview(removedFile);
      setBackgroundRemoved(true);
      const asked = removalMaskFromSearch(window.location.search);
      setRemovalEngine(asked === "server" && !serverFellBack ? "server" : "local");
      setRemovalProblem(serverFellBack ? "server-fallback" : fellBack ? "fallback" : null);
      setCrop({ x: 0, y: 0 });
      setZoom(1);
    } catch (error) {
      if (!stillCurrent()) {
        return;
      }
      if (!canvasReadbackIsStable()) {
        setRemovalProblem("shields");
      } else if (typeof navigator !== "undefined" && navigator.onLine === false) {
        setRemovalProblem("offline");
      } else if (error instanceof BackgroundFetchError && error.kind === "network") {
        setRemovalProblem("network");
      } else {
        setRemovalProblem("processing");
      }
    } finally {
      if (stillCurrent()) {
        setIsRemovingBackground(false);
        setRemovalProgress(null);
      }
    }
  };

  useEffect(() => {
    if (!isOpen && !isPageEditor) {
      return;
    }
    if (!canvasReadbackIsStable()) {
      setRemovalProblem("shields");
    }
  }, [isOpen, isPageEditor]);

  useEffect(() => {
    if (!isOpen && !isPageEditor) {
      return;
    }
    let cancelled = false;
    void prefetchBackgroundModel({
      publicPath: backgroundRemovalPublicPath(window.location.origin),
      onProgress: (percent) => {
        if (!cancelled) {
          setPrefetchPercent(percent);
        }
      },
    })
      .catch(() => undefined)
      .finally(() => {
        if (!cancelled) {
          setPrefetchPercent(null);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [isOpen, isPageEditor]);

  const handleRemoveBackgroundRef = useRef(handleRemoveBackground);
  handleRemoveBackgroundRef.current = handleRemoveBackground;

  useEffect(() => {
    if (!removeBackground || backgroundRemoved || isRemovingBackground) {
      return;
    }
    if (!workingImageUrl || !croppedAreaPixels) {
      return;
    }
    const generation = sourceGenerationRef.current;
    if (generation === 0 || startedGenerationRef.current === generation) {
      return;
    }
    startedGenerationRef.current = generation;
    void handleRemoveBackgroundRef.current();
  }, [backgroundRemoved, croppedAreaPixels, isRemovingBackground, removeBackground, workingImageUrl]);

  useEffect(() => {
    if (removalProblem !== "offline" && removalProblem !== "network") {
      return;
    }
    const onOnline = () => {
      void handleRemoveBackgroundRef.current();
    };
    window.addEventListener("online", onOnline);
    return () => window.removeEventListener("online", onOnline);
  }, [removalProblem]);

  const handleSave = async () => {
    if (!workingImageUrl || !croppedAreaPixels || !originalFile) {
      setErrorMessage(labels.removeBackgroundUnsupported);
      return;
    }
    if (!onSave) {
      setErrorMessage(labels.removeBackgroundUnsupported);
      return;
    }
    if (!consentConfirmed) {
      setErrorMessage(labels.consentLabel);
      return;
    }
    if (faceOutcome?.status !== "pass" && faceOutcome?.status !== "skipped") {
      return;
    }

    setIsSaving(true);
    setErrorMessage(null);
    try {
      const processedOutput = await renderPrintReadyImage(
        workingImageUrl,
        croppedAreaPixels,
        backgroundColor,
      );
      await onSave({
        processedImage: processedOutput,
        originalImage: originalFile,
        photoEditMetadata: {
          crop: croppedAreaPixels,
          zoom,
          output_width: OUTPUT_WIDTH,
          output_height: OUTPUT_HEIGHT,
          background_color: backgroundColor,
          background_removed: backgroundRemoved,
          aspect_ratio: memberPhotoAspectRatio,
          face_check: faceOutcome?.status === "pass" ? "pass" : "skipped",
          ...(faceOutcome?.status === "skipped"
            ? { face_check_reason: faceOutcome.reason }
            : {}),
        },
        photoConsentConfirmed: consentConfirmed,
      });
      if (isPageEditor) {
        resetEditorState();
        onCancelEditor?.();
      } else {
        closeEditor();
      }
    } catch (error) {
      setErrorMessage(
        error instanceof Error ? error.message : labels.removeBackgroundUnsupported
      );
    } finally {
      setIsSaving(false);
    }
  };

  const handleDelete = async () => {
    if (!onDelete) {
      return;
    }
    setIsDeleting(true);
    setErrorMessage(null);
    try {
      await onDelete();
    } catch (error) {
      setErrorMessage(
        error instanceof Error ? error.message : labels.removeBackgroundUnsupported
      );
    } finally {
      setIsDeleting(false);
    }
  };

  const handleCancel = () => {
    if (isPageEditor) {
      resetEditorState();
      onCancelEditor?.();
      return;
    }
    closeEditor();
  };

  const editorContent = (
    <div className="space-y-3">
      <div
        onDragOver={(event) => {
          event.preventDefault();
          setIsDragging(true);
        }}
        onDragLeave={() => setIsDragging(false)}
        onDrop={handleDrop}
        className={`rounded-[var(--radius-card)] border-2 border-dashed p-3 text-sm transition ${
          isDragging
            ? "border-foreground bg-secondary text-foreground"
            : "border-border text-muted"
        }`}
      >
        <p>{labels.dragDropLabel}</p>
        <div className="mt-3 flex flex-wrap gap-2">
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => sourceInputRef.current?.click()}
          >
            {labels.selectFileButton}
          </Button>
          <Button
            type="button"
            variant="outline"
            size="sm"
            disabled={isStartingCamera}
            onClick={() => {
              void startCamera();
            }}
          >
            {isStartingCamera
              ? (labels.cameraStarting ?? "Starting camera...")
              : labels.cameraButton}
          </Button>
        </div>
        {isCameraOpen ? (
          <div className="mt-4 space-y-3">
            <div ref={previewRef} className="relative overflow-hidden rounded-[var(--radius-card)] bg-[var(--scrim)]">
              <div className={previewFacing === "user" ? "-scale-x-100" : undefined}>
                <video
                  ref={videoRef}
                  autoPlay
                  playsInline
                  muted
                  className="mx-auto max-h-72 w-full bg-black object-contain"
                />
                {liveFrame && liveGuide ? (
                  <div
                    className="pointer-events-none absolute"
                    style={{ left: liveFrame.left, top: liveFrame.top, width: liveFrame.width, height: liveFrame.height }}
                  >
                    <FramingGuide reason={liveGuide} />
                  </div>
                ) : null}
              </div>
            </div>
            {liveGuide ? (
              <p role="status" aria-live="polite" className="flex items-center gap-2 text-xs text-muted">
                <GuideMark reason={liveGuide} />
                <span>{guideText(liveGuide)}</span>
              </p>
            ) : null}
            <div className="flex flex-wrap gap-2">
              <Button type="button" size="sm" onClick={capturePhoto}>
                {labels.cameraCaptureButton ?? "Take photo"}
              </Button>
              {canSwitchCamera ? (
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  disabled={isStartingCamera}
                  onClick={() => {
                    void flipCamera();
                  }}
                >
                  <SwitchCamera aria-hidden />
                  {labels.cameraSwitchButton ?? "Switch camera"}
                </Button>
              ) : null}
              <Button type="button" variant="outline" size="sm" onClick={stopCamera}>
                {labels.cameraCancelButton ?? "Cancel camera"}
              </Button>
            </div>
          </div>
        ) : null}
        <input
          ref={sourceInputRef}
          type="file"
          accept="image/jpeg,image/png,image/heic,image/heif"
          className="hidden"
          onChange={handleFileInput}
        />
        <input
          ref={cameraInputRef}
          type="file"
          accept="image/*"
          capture={cameraFacing === "user" ? "user" : "environment"}
          className="hidden"
          onChange={handleFileInput}
        />
      </div>

      {workingImageUrl ? (
        <>
          {/* The backdrop is the license-card paper colour, not a theme token. */}
          <div
            className="relative h-72 overflow-hidden rounded-[var(--radius-card)]"
            style={{ backgroundColor }}
          >
            <Cropper
              key={workingImageUrl}
              image={workingImageUrl}
              crop={crop}
              zoom={zoom}
              aspect={MEMBER_PHOTO_ASPECT}
              initialCroppedAreaPixels={removalPrintCrop ?? undefined}
              cropShape="rect"
              showGrid
              objectFit="contain"
              style={{ containerStyle: { backgroundColor }, mediaStyle: { backgroundColor } }}
              onCropChange={setCrop}
              onZoomChange={setZoom}
              onCropComplete={handleCropComplete}
              onCropSizeChange={setGuideSize}
            />
            {guideSize && guideReason() ? (
              <div
                className="pointer-events-none absolute left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2"
                style={{ width: guideSize.width, height: guideSize.height }}
              >
                <FramingGuide reason={guideReason() as FaceGuideReason} />
              </div>
            ) : null}
          </div>

          <div className="space-y-3">
            <label className="block text-xs font-medium text-muted">{labels.zoomLabel}</label>
            <Input
              type="range"
              min={1}
              max={3}
              step={0.01}
              value={zoom}
              onChange={(event) => setZoom(Number(event.target.value))}
            />
          </div>

          <div className="flex flex-col gap-3 sm:flex-row sm:items-start">
            {previewImageUrl ? (
              <div className="space-y-2">
                <p className="text-xs font-medium text-muted">{labels.previewTitle}</p>
                <div className="h-48 w-40 overflow-hidden rounded-[var(--radius-card)] border border-border bg-secondary">
                  {/* eslint-disable-next-line @next/next/no-img-element -- crop preview uses blob URL */}
                  <img
                    src={previewImageUrl}
                    alt={labels.currentPhotoAlt}
                    className="h-full w-full object-cover"
                  />
                </div>
              </div>
            ) : null}
            <div className="min-w-0 flex-1 space-y-3">
          <label className="flex items-start gap-2 text-sm text-foreground">
            <Checkbox
              checked={removeBackground}
              onCheckedChange={(checked) => {
                if (checked === true) {
                  startedGenerationRef.current = null;
                  setRemoveBackground(true);
                  return;
                }
                restoreOriginalPhoto();
              }}
            />
            <span>{labels.removeBackgroundButton}</span>
          </label>
          {isRemovingBackground ? (
            <p role="status" aria-live="polite" className="text-sm text-muted">
              {labels.removeBackgroundBusy}
            </p>
          ) : null}
          <div className="flex flex-wrap items-center gap-3">
            <span className="text-xs font-medium text-muted">{labels.backgroundColorLabel}</span>
            <span
              className="inline-block h-6 w-10 rounded-[var(--radius-card)] border border-border"
              style={{ backgroundColor }}
              data-testid="license-photo-background"
            />
            <div role="group" aria-label={labels.removalEngineGroup} className="inline-flex items-center gap-1">
              {(
                [
                  ["server", labels.removalServer],
                  ["local", labels.removalLocal],
                ] as const
              ).map(([engine, label]) => {
                const active = removalEngine === engine;
                return (
                  <span
                    key={engine}
                    data-testid={`removal-engine-${engine}`}
                    data-tone={active ? "success" : "neutral"}
                    aria-current={active ? "true" : undefined}
                    aria-label={
                      active
                        ? `${label}. ${engine === "server" ? labels.removalServerStatus : labels.removalLocalStatus}`
                        : label
                    }
                    className={`inline-flex h-5 items-center rounded-[var(--radius-chip)] border px-1.5 text-xs font-medium ${
                      active
                        ? "badge-success"
                        : "border-[var(--border)] bg-secondary text-[var(--default-foreground)]"
                    }`}
                  >
                    {label}
                  </span>
                );
              })}
            </div>
          </div>
          {removalEngine ? (
            <p role="status" aria-live="polite" className="text-xs text-muted">
              {removalEngine === "server" ? labels.removalServerStatus : labels.removalLocalStatus}
            </p>
          ) : null}
          {removalProgress ? (
            <RemovalProgressMeter
              phase={removalProgress.phase}
              downloadPercent={removalProgress.phase === "download" ? removalProgress.percent : undefined}
              label={removalProgressLabel(removalProgress)}
            />
          ) : faceProgress ? (
            <div className="space-y-1">
              <p className="text-xs text-muted">{faceProgressLabel(faceProgress as FaceCheckProgress)}</p>
              <div
                className="h-1.5 overflow-hidden rounded-full bg-secondary"
                role="progressbar"
                aria-valuemin={0}
                aria-valuemax={100}
                aria-valuenow={faceProgress.phase === "download" ? faceProgress.percent : undefined}
                aria-valuetext={faceProgressLabel(faceProgress as FaceCheckProgress)}
              >
                <div
                  className="h-full rounded-full bg-foreground"
                  style={{ width: `${faceProgressBarPercent(faceProgress as FaceCheckProgress)}%` }}
                />
              </div>
            </div>
          ) : null}
          {!faceProgress && faceOutcome ? (
            <p role="status" aria-live="polite" className="flex items-center gap-2 text-xs text-muted">
              {guideReason() ? <GuideMark reason={guideReason() as FaceGuideReason} /> : null}
              <span>{faceMessage()}</span>
            </p>
          ) : null}
            </div>
          </div>
        </>
      ) : null}

      <label className="flex items-start gap-2 text-sm text-foreground">
        <Checkbox
          checked={consentConfirmed}
          onCheckedChange={(checked) => setConsentConfirmed(Boolean(checked))}
        />
        <span>{labels.consentLabel}</span>
      </label>

      <ActionNotices error={errorMessage} onDismiss={() => setErrorMessage(null)} />
      {removalProblem || isRemovingBackground ? (
        <div className="flex flex-wrap items-center gap-2">
          {removalProblem ? (
            <PageNotice tone="warning">
              {removalProblem === "offline"
                ? labels.removeBackgroundOffline
                : removalProblem === "shields"
                  ? labels.removeBackgroundShields
                : removalProblem === "fallback"
                  ? labels.removeBackgroundFallback
                : removalProblem === "server-fallback"
                  ? labels.removeBackgroundServerFallback
                : removalProblem === "network"
                  ? labels.removeBackgroundWeak
                  : removalProblem === "retrying"
                    ? labels.removeBackgroundRetrying
                    : labels.removeBackgroundFailed}
            </PageNotice>
          ) : null}
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => {
              void handleRemoveBackground();
            }}
          >
            <RefreshCw aria-hidden />
            {labels.removeBackgroundRetry}
          </Button>
        </div>
      ) : null}
      {prefetchPercent !== null && !isRemovingBackground ? (
        <p className="text-xs text-muted">
          {labels.removeBackgroundDownload} {prefetchPercent}%
        </p>
      ) : null}

      <div className="flex justify-end gap-2">
        <Button type="button" variant="outline" onClick={handleCancel}>
          {labels.cancelButton}
        </Button>
        <Button
          type="button"
          disabled={!workingImageUrl || !consentConfirmed || isSaving || !faceAllowsSave}
          onClick={handleSave}
        >
          {isSaving ? labels.saveBusy : labels.saveButton}
        </Button>
      </div>
    </div>
  );

  return (
    <>
      {isPageEditor ? (
        <section ref={rootRef} className="rounded-[var(--radius-card)] bg-card p-3 border border-border">{editorContent}</section>
      ) : (
        <>
          <section className="rounded-[var(--radius-card)] bg-card p-3 border border-border">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div className="flex items-start gap-4">
                <div className="w-28 overflow-hidden rounded-[var(--radius-card)] border border-border bg-secondary" style={{ aspectRatio: memberPhotoAspectRatio }}>
                  {storedPhotoPreviewUrl ? (
                    /* eslint-disable-next-line @next/next/no-img-element -- stored photo can be blob or API URL */
                    <img
                      src={storedPhotoPreviewUrl}
                      alt={labels.currentPhotoAlt}
                      className="h-full w-full object-cover object-[50%_20%]"
                    />
                  ) : (
                    <div className="flex h-full items-center justify-center px-3 text-center text-xs text-muted">
                      {labels.emptyPhotoLabel}
                    </div>
                  )}
                </div>
                <div className="space-y-1">
                  <h3 className="text-base font-semibold text-foreground">{labels.sectionTitle}</h3>
                  <p className="text-sm text-muted">{labels.sectionSubtitle}</p>
                </div>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                {!readOnly ? (
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    onClick={() => (onEdit ? onEdit() : openEditor())}
                  >
                    {labels.changeButton}
                  </Button>
                ) : null}
                {hasStoredPhoto && onDownload ? (
                  <Button type="button" variant="outline" size="sm" onClick={onDownload}>
                    {labels.downloadButton}
                  </Button>
                ) : null}
                {hasStoredPhoto && onDelete && !readOnly ? (
                  <Button
                    type="button"
                    variant="destructive"
                    size="sm"
                    onClick={handleDelete}
                    disabled={isDeleting}
                  >
                    {labels.removeButton}
                  </Button>
                ) : null}
              </div>
            </div>
          </section>

          <Modal
            title={labels.modalTitle}
            description={labels.modalDescription}
            isOpen={isOpen}
            onClose={closeEditor}
          >
            {editorContent}
          </Modal>
        </>
      )}
    </>
  );
}
