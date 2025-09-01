import os
import torch
import hashlib
# import numpy as np
import folder_paths
from pathlib import Path
from .config import CACHE_DIR
from .functions import AlwaysEqualProxy, compare_revision

any_type     = AlwaysEqualProxy("*")
lazy_options = {"lazy": True} if compare_revision(2543) else {}

class caching_condition_advanced:
    @classmethod
    def INPUT_TYPES(cls):
        cached_files = cls.get_cached_files()
        
        return {
            "required": {
                "mode": (["save_new", "load_existing"], {"default": "save_new"}),
                "cache_name": ("STRING", {"default": "my_conditioning"}),
                "original_text": ("STRING", {"multiline": True}),
                "force_recreate": ("BOOLEAN", {"default": False}),
            },
            "optional": {
                "conditioning": ("CONDITIONING", lazy_options),
                "load_from_cache": (cached_files, {"default": cached_files[0] if cached_files else ""}),
            }
        }

    RETURN_TYPES = ("CONDITIONING", "STRING",)
    RETURN_NAMES = ("conditioning", "original_text",)
    FUNCTION     = "caching_condition_advanced"
    CATEGORY     = "caching_to_not_waste"

    @classmethod
    def get_cached_files(cls):
        """Get list of available cached conditioning files"""
        try:
            os.makedirs(CACHE_DIR, exist_ok=True)
            cache_files = []
            
            for filename in os.listdir(CACHE_DIR):
                if filename.endswith('.pt'):
                    cache_name = filename[:-3]
                    cache_files.append(cache_name)
            
            cache_files.sort()

            return cache_files if cache_files else [""]
            
        except Exception as e:
            print(f"[CachingConditionAdvanced] Error reading cache directory: {e}")
            return [""]

    def check_lazy_status(self, mode, cache_name, original_text, force_recreate, conditioning, load_from_cache):
        """Check if we can use cached data without needing the conditioning input"""
        if mode == "load_existing":
            return None
        elif mode == "save_new":
            if cache_name.strip():
                sanitized_name = self.sanitize_filename(cache_name)
                file_path = os.path.join(CACHE_DIR, f"{sanitized_name}.pt")
                file_path = self._resolve_path(file_path)
                
                if os.path.exists(file_path) and not force_recreate:
                    return None
                else:
                    return ["conditioning"]
        return None

    def caching_condition_advanced(self, mode, cache_name, original_text, force_recreate, conditioning=None, load_from_cache=""):
        # print(f"[DEBUG] caching_condition_advanced called with:")
        # print(f"  - mode: {mode}")
        # print(f"  - cache_name: '{cache_name}'")
        # print(f"  - conditioning: {conditioning}")
        # print(f"  - conditioning type: {type(conditioning)}")
        # print(f"  - force_recreate: {force_recreate}")
        # print(f"  - load_from_cache: '{load_from_cache}'")
        
        os.makedirs(CACHE_DIR, exist_ok=True)

        if mode == "load_existing":
            return self.load_existing_cache(load_from_cache, original_text)
        else:  
            return self.save_new_cache(cache_name, original_text, conditioning, force_recreate)

    def load_existing_cache(self, load_from_cache, original_text):
        """Load conditioning from an existing cached file"""
        if not load_from_cache:
            raise ValueError("No cached file selected for loading")
        
        file_path = os.path.join(CACHE_DIR, f"{load_from_cache}.pt")
        file_path = self._resolve_path(file_path)
        
        if not os.path.exists(file_path):
            raise ValueError(f"Cached file not found: {load_from_cache}.pt")
        
        cached_tensor = torch.load(file_path, map_location='cpu')
        print(f"\n\n[CachingConditionAdvanced] Loading conditioning from cache: {load_from_cache}.pt\n")
        return (cached_tensor, original_text)

    def save_new_cache(self, cache_name, original_text, conditioning, force_recreate):
        """Save new conditioning to cache with custom name"""
        # print(f"[DEBUG] save_new_cache called with:")
        # print(f"  - cache_name: '{cache_name}'")
        # print(f"  - conditioning: {conditioning}")
        # print(f"  - conditioning type: {type(conditioning)}")
        # print(f"  - force_recreate: {force_recreate}")
        
        if not cache_name.strip():
            raise ValueError("Cache name cannot be empty")
        
        sanitized_name = self.sanitize_filename(cache_name)
        file_path = os.path.join(CACHE_DIR, f"{sanitized_name}.pt")
        file_path = self._resolve_path(file_path)

        # print(f"[DEBUG] Sanitized cache name: '{sanitized_name}'")
        # print(f"[DEBUG] File path: {file_path}")
        # print(f"[DEBUG] File exists: {os.path.exists(file_path)}")

        if os.path.exists(file_path) and not force_recreate:
            cached_tensor = torch.load(file_path, map_location='cpu')
            print(f"\n\n[CachingConditionAdvanced] Loading existing cache: {sanitized_name}.pt (use force_recreate=True to overwrite)\n")
            return (cached_tensor, original_text)

        # print(f"[DEBUG] About to check conditioning: {conditioning}")
        # print(f"[DEBUG] Conditioning is None: {conditioning is None}")
        
        if conditioning is None:
            # print("[DEBUG] Conditioning is None - checking if this is expected...")
            # print("[DEBUG] This might be due to lazy loading or missing connection")
            raise ValueError(f"No conditioning input provided for creating new cache '{sanitized_name}'. Please connect conditioning input.")

        # print(f"[DEBUG] Saving conditioning to: {file_path}")
        torch.save(conditioning, file_path)
        print(f"\n\n[CachingConditionAdvanced] Saved conditioning to cache: {sanitized_name}.pt\n")
        return (conditioning, original_text)

    def sanitize_filename(self, filename):
        """Remove invalid characters from filename"""
        invalid_chars = '<>:"/\\|?*'
        for char in invalid_chars:
            filename = filename.replace(char, '_')
        
        filename = filename.strip(' .')
        
        if not filename:
            filename = "unnamed_conditioning"
            
        return filename

    def _resolve_path(self, path_str) -> Path:
        return Path(folder_paths.get_annotated_filepath(path_str))

    @classmethod
    def IS_CHANGED(cls, mode, cache_name, original_text, force_recreate, conditioning=None, load_from_cache=""):
        if mode == "load_existing":
            return hashlib.sha256(f"{mode}_{load_from_cache}".encode('utf-8')).hexdigest()
        else:
            return hashlib.sha256(f"{mode}_{cache_name}_{original_text}_{force_recreate}".encode('utf-8')).hexdigest()

    @classmethod
    def VALIDATE_INPUTS(cls, mode, cache_name, original_text, force_recreate, conditioning=None, load_from_cache=""):
        """Validate inputs before execution"""
        if mode == "load_existing":
            if not load_from_cache:
                return "Please select a cached file to load"
            
            cache_path = os.path.join(CACHE_DIR, f"{load_from_cache}.pt")
            if not os.path.exists(cache_path):
                return f"Selected cache file does not exist: {load_from_cache}.pt"
        
        elif mode == "save_new":
            if not cache_name.strip():
                return "Cache name cannot be empty"
        
        return True

    @staticmethod
    def _sanitize_filename_static(filename):
        """Static version of sanitize_filename for validation"""
        invalid_chars = '<>:"/\\|?*'
        for char in invalid_chars:
            filename = filename.replace(char, '_')
        filename = filename.strip(' .')
        if not filename:
            filename = "unnamed_conditioning"
        return filename

class load_cached_conditioning:
    @classmethod
    def INPUT_TYPES(cls):
        cached_files = cls.get_cached_files()
        
        return {
            "required": {
                "cached_conditioning": (cached_files, {"default": cached_files[0] if cached_files else ""}),
            },
        }

    RETURN_TYPES = ("CONDITIONING",)
    RETURN_NAMES = ("conditioning",)
    FUNCTION     = "load_cached_conditioning"
    CATEGORY     = "caching_to_not_waste"

    @classmethod
    def get_cached_files(cls):
        """Get list of available cached conditioning files"""
        try:
            os.makedirs(CACHE_DIR, exist_ok=True)
            cache_files = []
            
            for filename in os.listdir(CACHE_DIR):
                if filename.endswith('.pt'):
                    # Remove .pt extension for display
                    cache_name = filename[:-3]
                    cache_files.append(cache_name)
            
            cache_files.sort()
            
            return cache_files if cache_files else ["no_cache_files_found"]
            
        except Exception as e:
            print(f"[LoadCachedConditioning] Error reading cache directory: {e}")
            return ["error_reading_cache"]

    def load_cached_conditioning(self, cached_conditioning):
        """Load conditioning from selected cached file"""
        if cached_conditioning in ["no_cache_files_found", "error_reading_cache", ""]:
            raise ValueError("No valid cached conditioning file selected")
        
        file_path = os.path.join(CACHE_DIR, f"{cached_conditioning}.pt")
        file_path = self._resolve_path(file_path)
        
        if not os.path.exists(file_path):
            raise ValueError(f"Cached conditioning not found: {cached_conditioning}.pt")
        
        try:
            cached_tensor = torch.load(file_path, map_location='cpu')
            print(f"\n[LoadCachedConditioning] Loaded: {cached_conditioning}.pt\n")
            return (cached_tensor,)
        except Exception as e:
            raise ValueError(f"Error loading cached conditioning '{cached_conditioning}': {str(e)}")

    def _resolve_path(self, path_str) -> Path:
        return Path(folder_paths.get_annotated_filepath(path_str))

    @classmethod
    def IS_CHANGED(cls, cached_conditioning):
        return cached_conditioning

    @classmethod
    def VALIDATE_INPUTS(cls, cached_conditioning):
        """Validate inputs before execution"""
        if cached_conditioning in ["no_cache_files_found", "error_reading_cache", ""]:
            return "No cached conditioning files available"
        
        cache_path = os.path.join(CACHE_DIR, f"{cached_conditioning}.pt")
        if not os.path.exists(cache_path):
            return f"Selected cache file does not exist: {cached_conditioning}.pt"
        
        return True
        
class caching_condition:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "identification": ("STRING", {"default": "conditioning"}),
                "original_text": ("STRING", {"multiline": True}),
                "conditioning": ("CONDITIONING", lazy_options),
                "force_recreate": ("BOOLEAN", {"default": False}),
            },
        }

    RETURN_TYPES = ("CONDITIONING", "STRING",)
    RETURN_NAMES = ("conditioning", "original_text",)
    FUNCTION     = "caching_condition"
    CATEGORY     = "caching_to_not_waste"

    def caching_condition(self, identification, original_text, conditioning, force_recreate):
        os.makedirs(CACHE_DIR, exist_ok=True)

        file_path = self.reference_cache_path(original_text, identification)

        if os.path.exists(file_path) and not force_recreate:
            return self.return_cached_conditioning(file_path, original_text)

        return self.execute(conditioning, file_path, original_text)

    def reference_cache_path(self, original_text, identification):
        md5_hash = hashlib.md5(original_text.encode('utf-8')).hexdigest()
        filename = f"{identification}_{md5_hash}.pt"
        file_path = os.path.join(CACHE_DIR, filename)
        return self._resolve_path(file_path)

    def _resolve_path(self, path_str) -> Path:
        return Path(folder_paths.get_annotated_filepath(path_str))

    def return_cached_conditioning(self, file_path, original_text):
        cached_tensor = torch.load(file_path, map_location='cpu')
        return (cached_tensor, original_text)

    def execute(self, conditioning, file_path, original_text):
        print("\n\n[CachingCondition] Saving conditioning to cache...\n")
        torch.save(conditioning, file_path)
        return (conditioning, original_text)

    @classmethod
    def IS_CHANGED(cls, original_text, conditioning, force_recreate, identification=None):
        return hashlib.sha256(original_text.encode('utf-8')).hexdigest()

    def check_lazy_status(self, identification, original_text, conditioning, force_recreate):
        file_path = self.reference_cache_path(original_text, identification)

        if os.path.exists(file_path) and not force_recreate:
            return self.return_cached_conditioning(file_path, original_text)

        return ["conditioning"]

