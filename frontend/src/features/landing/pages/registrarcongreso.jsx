import { useState, useEffect, useCallback, useRef } from 'react';
import apiClient from '../../shared/api/apiClient';
import { useAuth } from '../auth/context/AuthContext';
import './registrarcongreso.css';

const CONGRESO_INICIAL = {
  nombre_congreso: 'CONING',
  edicion_congreso: '',
  modalidad_congreso: 'Híbrida',
  ubicacion_sede: 'FES Cuautitlán, UNAM',
  issn: '',
  url_revista: '',
  contacto_correo: '',
  contacto_telefono: '',
  correo_congreso: '',
  contraseña_aplicacion: '',
};

const ARCHIVOS_CONGRESO_VACIOS = {
  convocatoria: null,
  aviso_privacidad: null,
  terminos_condiciones: null,
  plantilla_extenso: null,
  plantilla_constancia: null,
  plantilla_fondo_videoponencia: null,
  plantilla_presentacion: null,
  plantilla_autores: null,
  qr_congreso: null,
};

const ARCHIVOS_PAGINA_VACIOS = {
  banner: null,
  cartel: null,
  logo_congreso: null,
  logo_departamento: null,
  programa: null,
  imagen_login: null,
  imagen_contraseña: null,
  imagen_crearCuenta: null,
};

const PATROCINADOR_VACIO = {
  id: null,
  nombre: '',
  tipo: '',
  activo: true,
  logo: null,
  logoActualUrl: null,
  eliminarLogo: false,
};

const MODALIDAD_A_FORM = {
  Online: 'Virtual',
  Híbrido: 'Híbrida',
  Presencial: 'Presencial',
  Virtual: 'Virtual',
  Híbrida: 'Híbrida',
};

const CAMPOS_CONGRESO_ARCHIVO = [
  { name: 'convocatoria', label: 'Convocatoria Oficial (PDF)', accept: '.pdf', exts: ['pdf'], maxMb: null },
  { name: 'aviso_privacidad', label: 'Aviso de Privacidad (PDF)', accept: '.pdf', exts: ['pdf'], maxMb: null },
  { name: 'terminos_condiciones', label: 'Términos y Condiciones (PDF)', accept: '.pdf', exts: ['pdf'], maxMb: null },
  { name: 'plantilla_extenso', label: 'Plantilla de Extenso (.DOC / .DOCX)', accept: '.doc,.docx', exts: ['doc', 'docx'], maxMb: null },
  { name: 'plantilla_constancia', label: 'Plantilla de Constancia (.DOC / .DOCX · uso interno)', accept: '.doc,.docx', exts: ['doc', 'docx'], maxMb: null },
  { name: 'plantilla_fondo_videoponencia', label: 'Plantilla Fondo Videoponencia (.DOC / .DOCX)', accept: '.doc,.docx', exts: ['doc', 'docx'], maxMb: null },
  { name: 'plantilla_presentacion', label: 'Plantilla de Presentación (.DOC / .DOCX)', accept: '.doc,.docx', exts: ['doc', 'docx'], maxMb: null },
  { name: 'plantilla_autores', label: 'Plantilla para Autores (.DOC / .DOCX)', accept: '.doc,.docx', exts: ['doc', 'docx'], maxMb: null },
  { name: 'qr_congreso', label: 'Código QR del Congreso (JPG / PNG)', accept: '.jpg,.jpeg,.png', exts: ['jpg', 'jpeg', 'png'], maxMb: null },
];

const CAMPOS_PAGINA_ARCHIVO = [
  { name: 'banner', modelKey: 'banner', label: 'Banner Principal (JPG/JPEG, máx. 2 MB)', accept: '.jpg,.jpeg', exts: ['jpg', 'jpeg'], maxMb: 2 },
  { name: 'cartel', modelKey: 'cartel', label: 'Cartel Promocional (JPG/JPEG, máx. 2 MB)', accept: '.jpg,.jpeg', exts: ['jpg', 'jpeg'], maxMb: 2 },
  { name: 'logo_congreso', modelKey: 'logo_congreso', label: 'Logo del Congreso (JPG/JPEG, máx. 2 MB)', accept: '.jpg,.jpeg', exts: ['jpg', 'jpeg'], maxMb: 2 },
  { name: 'logo_departamento', modelKey: 'logo_departamento', label: 'Logo del Departamento (JPG/JPEG, máx. 2 MB)', accept: '.jpg,.jpeg', exts: ['jpg', 'jpeg'], maxMb: 2 },
  { name: 'programa', modelKey: 'programa', label: 'Programa General (PDF, máx. 5 MB)', accept: '.pdf', exts: ['pdf'], maxMb: 5 },
  { name: 'imagen_login', modelKey: 'imagen_login', label: 'Imagen Inicio de Sesión (JPG/JPEG, máx. 2 MB)', accept: '.jpg,.jpeg', exts: ['jpg', 'jpeg'], maxMb: 2 },
  { name: 'imagen_contraseña', modelKey: 'imagen_contrasena', label: 'Imagen Recuperar Contraseña (JPG/JPEG, máx. 2 MB)', accept: '.jpg,.jpeg', exts: ['jpg', 'jpeg'], maxMb: 2 },
  { name: 'imagen_crearCuenta', modelKey: 'imagen_crear_cuenta', label: 'Imagen Crear Cuenta (JPG/JPEG, máx. 2 MB)', accept: '.jpg,.jpeg', exts: ['jpg', 'jpeg'], maxMb: 2 },
];

function validarArchivo(file, exts, maxMb) {
  if (!file) return null;
  const ext = file.name.includes('.') ? file.name.split('.').pop().toLowerCase() : '';
  if (exts && !exts.includes(ext)) {
    return `Formato no válido (.${ext || '?'}). Se permiten: ${exts.map((e) => `.${e}`).join(', ')}.`;
  }
  if (maxMb && file.size > maxMb * 1024 * 1024) {
    return `El archivo supera el límite de ${maxMb} MB.`;
  }
  return null;
}

function normalizarHex(color) {
  return typeof color === 'string' && /^#[0-9a-fA-F]{6}$/.test(color) ? color : '#002B49';
}

function extraerError(error, fallback) {
  return error?.response?.data?.detail || error?.message || fallback;
}

export default function RegistrarCongreso() {
  const { accessToken } = useAuth();
  const formRef = useRef(null);

  const getAuthHeaders = useCallback(() => {
    const token = accessToken || localStorage.getItem('access_token');
    return token ? { Authorization: `Bearer ${token}` } : {};
  }, [accessToken]);

  // Modo: crear nuevo o editar existente
  const [modo, setModo] = useState('crear');
  const [congresosDisponibles, setCongresosDisponibles] = useState([]);
  const [congresoEditId, setCongresoEditId] = useState('');
  const [cargandoEdicion, setCargandoEdicion] = useState(false);
  const [tieneContrasenaGuardada, setTieneContrasenaGuardada] = useState(false);

  // Datos principales de Congreso y Pagina
  const [congreso, setCongreso] = useState(CONGRESO_INICIAL);
  const [archivosCongreso, setArchivosCongreso] = useState(ARCHIVOS_CONGRESO_VACIOS);
  const [urlsCongresoActuales, setUrlsCongresoActuales] = useState({});

  const [colorBanner, setColorBanner] = useState('#002B49');
  const [archivosPagina, setArchivosPagina] = useState(ARCHIVOS_PAGINA_VACIOS);
  const [urlsPaginaActuales, setUrlsPaginaActuales] = useState({});
  const [archivosAEliminar, setArchivosAEliminar] = useState([]);

  // Vistas previas locales
  const [previewBanner, setPreviewBanner] = useState(null);
  const [previewLogo, setPreviewLogo] = useState(null);
  const [showPassword, setShowPassword] = useState(false);
  const [erroresArchivo, setErroresArchivo] = useState({});

  // Catálogos reales desde el backend
  const [catFechas, setCatFechas] = useState([]);
  const [catActividades, setCatActividades] = useState([]);
  const [catCuotas, setCatCuotas] = useState([]);
  const [catTiposPatrocinador, setCatTiposPatrocinador] = useState([]);
  const [patrocinadoresLista, setPatrocinadoresLista] = useState([]);
  const [avisoCatalogos, setAvisoCatalogos] = useState('');

  // Relaciones del congreso
  const [fechasAsignadas, setFechasAsignadas] = useState([]);
  const [actividadesActivas, setActividadesActivas] = useState([]);
  const [cuotasAsignadas, setCuotasAsignadas] = useState([]);
  const [patrocinadoresActivos, setPatrocinadoresActivos] = useState([]);

  // CRUD de Patrocinadores y Tipos
  const [mostrarFormPatrocinador, setMostrarFormPatrocinador] = useState(false);
  const [formPat, setFormPat] = useState(PATROCINADOR_VACIO);
  const [previewLogoPat, setPreviewLogoPat] = useState(null);
  const [guardandoPat, setGuardandoPat] = useState(false);
  const [mensajePat, setMensajePat] = useState({ tipo: '', texto: '' });
  const [nuevoTipoNombre, setNuevoTipoNombre] = useState('');
  const [guardandoTipo, setGuardandoTipo] = useState(false);

  const [enviando, setEnviando] = useState(false);
  const [mensaje, setMensaje] = useState({ tipo: '', texto: '' });

  // Limpiar blob URLs al cambiar o desmontar
  useEffect(() => {
    return () => {
      if (previewBanner?.startsWith('blob:')) URL.revokeObjectURL(previewBanner);
    };
  }, [previewBanner]);

  useEffect(() => {
    return () => {
      if (previewLogo?.startsWith('blob:')) URL.revokeObjectURL(previewLogo);
    };
  }, [previewLogo]);

  useEffect(() => {
    return () => {
      if (previewLogoPat?.startsWith('blob:')) URL.revokeObjectURL(previewLogoPat);
    };
  }, [previewLogoPat]);

  const cargarCongresos = useCallback(async () => {
    const token = accessToken || localStorage.getItem('access_token');
    if (!token) return;
    try {
      const { data } = await apiClient.get('/congresos/', { headers: getAuthHeaders() });
      setCongresosDisponibles(data?.congresos || []);
    } catch {
      // Si no hay permiso aún o expiró la sesión, se informa al intentar editar/guardar
    }
  }, [accessToken, getAuthHeaders]);

  const cargarPatrocinadoresAdmin = useCallback(async () => {
    const token = accessToken || localStorage.getItem('access_token');
    if (!token) return false;
    try {
      const [resPat, resTipos] = await Promise.all([
        apiClient.get('/patrocinadores/', { headers: getAuthHeaders() }),
        apiClient.get('/tipos-patrocinador/', { headers: getAuthHeaders() }),
      ]);
      setPatrocinadoresLista(resPat.data?.patrocinadores || []);
      setCatTiposPatrocinador(resTipos.data?.tipos || []);
      return true;
    } catch {
      return false;
    }
  }, [accessToken, getAuthHeaders]);

  const cargarCatalogos = useCallback(async () => {
    try {
      const { data } = await apiClient.get('/catalogos-congreso/');
      setCatFechas(data?.fechas || []);
      setCatActividades(data?.actividades || []);
      setCatCuotas(data?.cuotas || []);
      setAvisoCatalogos('');

      const cargoAdminPat = await cargarPatrocinadoresAdmin();
      if (!cargoAdminPat) {
        setPatrocinadoresLista(
          (data?.patrocinadores || []).map((p) => ({
            id: p.id_patrocinador,
            nombre: p.nombre_patrocinador,
            tipo: p.tipo_id,
            tipo_nombre: p.tipo_nombre || '',
            logo: p.logo || null,
            activo: p.activo ?? true,
          }))
        );
        setCatTiposPatrocinador(data?.tipos_patrocinador || []);
      }
    } catch {
      setAvisoCatalogos('No se pudieron cargar los catálogos desde el servidor. Verifica que el backend esté activo.');
    }
  }, [cargarPatrocinadoresAdmin]);

  useEffect(() => {
    cargarCatalogos();
    cargarCongresos();
  }, [cargarCatalogos, cargarCongresos]);

  const resetearFormulario = () => {
    setCongreso(CONGRESO_INICIAL);
    setArchivosCongreso(ARCHIVOS_CONGRESO_VACIOS);
    setUrlsCongresoActuales({});
    setColorBanner('#002B49');
    setArchivosPagina(ARCHIVOS_PAGINA_VACIOS);
    setUrlsPaginaActuales({});
    setArchivosAEliminar([]);
    setPreviewBanner(null);
    setPreviewLogo(null);
    setErroresArchivo({});
    setFechasAsignadas([]);
    setActividadesActivas([]);
    setCuotasAsignadas([]);
    setPatrocinadoresActivos([]);
    setTieneContrasenaGuardada(false);
    setMensaje({ tipo: '', texto: '' });
    if (formRef.current) formRef.current.reset();
  };

  const cambiarModo = (nuevoModo) => {
    setModo(nuevoModo);
    setCongresoEditId('');
    resetearFormulario();
  };

  const cargarCongresoParaEditar = async (id) => {
    setCongresoEditId(id);
    setMensaje({ tipo: '', texto: '' });
    setErroresArchivo({});
    setArchivosAEliminar([]);
    setArchivosCongreso(ARCHIVOS_CONGRESO_VACIOS);
    setArchivosPagina(ARCHIVOS_PAGINA_VACIOS);
    if (formRef.current) formRef.current.reset();

    if (!id) {
      resetearFormulario();
      return;
    }

    setCargandoEdicion(true);
    try {
      const { data } = await apiClient.get(`/congresos/${id}/`, { headers: getAuthHeaders() });
      const c = data.congreso;
      setCongreso({
        nombre_congreso: c.nombre_congreso || '',
        edicion_congreso: c.edicion_congreso ?? '',
        modalidad_congreso: MODALIDAD_A_FORM[c.modalidad_congreso] || 'Presencial',
        ubicacion_sede: c.ubicacion_sede || '',
        issn: c.issn || '',
        url_revista: c.url_revista || '',
        contacto_correo: c.contacto_correo || '',
        contacto_telefono: c.contacto_telefono || '',
        correo_congreso: c.correo_congreso || '',
        contraseña_aplicacion: '',
      });
      setTieneContrasenaGuardada(Boolean(c.tiene_contrasena_aplicacion));

      setUrlsCongresoActuales({
        convocatoria: c.convocatoria || null,
        aviso_privacidad: c.aviso_privacidad || null,
        terminos_condiciones: c.terminos_condiciones || null,
        plantilla_extenso: c.plantilla_extenso || null,
        plantilla_constancia: c.plantilla_constancia || null,
        plantilla_fondo_videoponencia: c.plantilla_fondo_videoponencia || null,
        plantilla_presentacion: c.plantilla_presentacion || null,
        plantilla_autores: c.plantilla_autores || null,
        qr_congreso: c.qr_congreso || null,
      });

      const pag = c.pagina || {};
      setColorBanner(normalizarHex(pag.color_banner));
      setUrlsPaginaActuales({
        banner: pag.banner || null,
        cartel: pag.cartel || null,
        logo_congreso: pag.logo_congreso || null,
        logo_departamento: pag.logo_departamento || null,
        programa: pag.programa || null,
        imagen_login: pag.imagen_login || null,
        imagen_contraseña: pag.imagen_contrasena || null,
        imagen_crearCuenta: pag.imagen_crear_cuenta || null,
      });
      setPreviewBanner(pag.banner || null);
      setPreviewLogo(pag.logo_congreso || null);

      setFechasAsignadas(
        (c.fechas || []).map((f) => ({
          id_fecha: f.id_fecha,
          fecha_inicio: f.fecha_inicio,
          fecha_fin: f.fecha_fin,
        }))
      );
      setActividadesActivas(
        (c.actividades || []).filter((a) => a.activo).map((a) => a.id_actividad)
      );
      setCuotasAsignadas(
        (c.cuotas || []).map((q) => ({
          id_Cuota: q.id_Cuota ?? q.id_concepto,
          importe: q.importe,
        }))
      );
      setPatrocinadoresActivos(c.patrocinadores || []);
    } catch (error) {
      setMensaje({ tipo: 'error', texto: extraerError(error, 'No se pudo cargar la información del congreso.') });
    } finally {
      setCargandoEdicion(false);
    }
  };

  const handleCongresoChange = (e) => {
    const { name, value } = e.target;
    setCongreso((prev) => ({ ...prev, [name]: value }));
  };

  const toggleEliminarArchivo = (campoModelKey) => {
    setArchivosAEliminar((prev) =>
      prev.includes(campoModelKey) ? prev.filter((k) => k !== campoModelKey) : [...prev, campoModelKey]
    );
  };

  const handleFileCongreso = (e, config) => {
    const file = e.target.files?.[0] || null;
    const error = validarArchivo(file, config.exts, config.maxMb);
    setErroresArchivo((prev) => ({ ...prev, [config.name]: error }));
    if (error) {
      e.target.value = '';
      setArchivosCongreso((prev) => ({ ...prev, [config.name]: null }));
      return;
    }
    setArchivosCongreso((prev) => ({ ...prev, [config.name]: file }));
    if (file) {
      setArchivosAEliminar((prev) => prev.filter((k) => k !== config.name));
    }
  };

  const handleFilePagina = (e, config) => {
    const file = e.target.files?.[0] || null;
    const error = validarArchivo(file, config.exts, config.maxMb);
    setErroresArchivo((prev) => ({ ...prev, [config.name]: error }));
    if (error) {
      e.target.value = '';
      setArchivosPagina((prev) => ({ ...prev, [config.name]: null }));
      return;
    }
    setArchivosPagina((prev) => ({ ...prev, [config.name]: file }));
    if (file) {
      setArchivosAEliminar((prev) => prev.filter((k) => k !== config.modelKey));
    }

    if (config.name === 'banner') {
      setPreviewBanner(file ? URL.createObjectURL(file) : urlsPaginaActuales.banner || null);
    }
    if (config.name === 'logo_congreso') {
      setPreviewLogo(file ? URL.createObjectURL(file) : urlsPaginaActuales.logo_congreso || null);
    }
  };

  // Manejadores de fechas
  const agregarFecha = () => {
    if (!catFechas.length) return;
    const yaUsadas = new Set(fechasAsignadas.map((f) => f.id_fecha));
    const disponible = catFechas.find((cf) => !yaUsadas.has(cf.id_fechas)) || catFechas[0];
    setFechasAsignadas((prev) => [
      ...prev,
      { id_fecha: disponible.id_fechas, fecha_inicio: '', fecha_fin: '' },
    ]);
  };

  const actualizarFecha = (index, campo, valor) => {
    setFechasAsignadas((prev) =>
      prev.map((item, i) => (i === index ? { ...item, [campo]: valor } : item))
    );
  };

  const eliminarFecha = (index) => {
    setFechasAsignadas((prev) => prev.filter((_, i) => i !== index));
  };

  // Manejadores de cuotas
  const agregarCuota = () => {
    if (!catCuotas.length) return;
    const yaUsadas = new Set(cuotasAsignadas.map((c) => c.id_Cuota));
    const disponible = catCuotas.find((cc) => !yaUsadas.has(cc.id_cuota)) || catCuotas[0];
    setCuotasAsignadas((prev) => [
      ...prev,
      { id_Cuota: disponible.id_cuota, importe: '' },
    ]);
  };

  const actualizarCuota = (index, campo, valor) => {
    setCuotasAsignadas((prev) =>
      prev.map((item, i) => (i === index ? { ...item, [campo]: valor } : item))
    );
  };

  const eliminarCuota = (index) => {
    setCuotasAsignadas((prev) => prev.filter((_, i) => i !== index));
  };

  const toggleSeleccion = (id, setLista) => {
    setLista((prev) => (prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id]));
  };

  // CRUD Tipos de Patrocinador
  const crearTipoPatrocinador = async () => {
    const nombre = nuevoTipoNombre.trim();
    if (!nombre) return;
    setGuardandoTipo(true);
    setMensajePat({ tipo: '', texto: '' });
    try {
      const { data } = await apiClient.post(
        '/tipos-patrocinador/',
        { nombre },
        { headers: getAuthHeaders() }
      );
      setCatTiposPatrocinador((prev) =>
        [...prev, data.tipo].sort((a, b) => a.nombre.localeCompare(b.nombre))
      );
      setFormPat((prev) => ({ ...prev, tipo: data.tipo.id }));
      setNuevoTipoNombre('');
      setMensajePat({ tipo: 'exito', texto: `Tipo «${data.tipo.nombre}» creado.` });
    } catch (error) {
      setMensajePat({ tipo: 'error', texto: extraerError(error, 'No se pudo crear el tipo de patrocinador.') });
    } finally {
      setGuardandoTipo(false);
    }
  };

  // CRUD Patrocinadores
  const abrirNuevoPatrocinador = () => {
    setMensajePat({ tipo: '', texto: '' });
    setPreviewLogoPat(null);
    setFormPat({
      ...PATROCINADOR_VACIO,
      tipo: catTiposPatrocinador[0]?.id || '',
    });
    setMostrarFormPatrocinador(true);
  };

  const abrirEditarPatrocinador = (pat) => {
    setMensajePat({ tipo: '', texto: '' });
    setPreviewLogoPat(pat.logo || null);
    setFormPat({
      id: pat.id,
      nombre: pat.nombre,
      tipo: pat.tipo,
      activo: Boolean(pat.activo),
      logo: null,
      logoActualUrl: pat.logo || null,
      eliminarLogo: false,
    });
    setMostrarFormPatrocinador(true);
  };

  const cerrarFormPatrocinador = () => {
    setMostrarFormPatrocinador(false);
    setFormPat(PATROCINADOR_VACIO);
    setPreviewLogoPat(null);
  };

  const handleLogoPatrocinador = (e) => {
    const file = e.target.files?.[0] || null;
    const error = validarArchivo(file, ['jpg', 'jpeg', 'png'], 2);
    if (error) {
      e.target.value = '';
      setMensajePat({ tipo: 'error', texto: error });
      return;
    }
    setMensajePat({ tipo: '', texto: '' });
    setFormPat((prev) => ({ ...prev, logo: file, eliminarLogo: false }));
    setPreviewLogoPat(file ? URL.createObjectURL(file) : formPat.logoActualUrl || null);
  };

  const guardarPatrocinador = async () => {
    if (!formPat.nombre.trim()) {
      setMensajePat({ tipo: 'error', texto: 'Escribe el nombre del patrocinador.' });
      return;
    }
    if (!formPat.tipo) {
      setMensajePat({ tipo: 'error', texto: 'Selecciona o crea un tipo de patrocinador.' });
      return;
    }

    setGuardandoPat(true);
    setMensajePat({ tipo: '', texto: '' });
    try {
      const fd = new FormData();
      fd.append('nombre', formPat.nombre.trim());
      fd.append('tipo', String(formPat.tipo));
      fd.append('activo', String(formPat.activo));
      if (formPat.logo) {
        fd.append('logo', formPat.logo);
      } else if (formPat.eliminarLogo) {
        fd.append('eliminar_logo', 'true');
      }

      if (formPat.id) {
        await apiClient.patch(`/patrocinadores/${formPat.id}/`, fd, { headers: getAuthHeaders() });
        setMensajePat({ tipo: 'exito', texto: 'Patrocinador actualizado.' });
      } else {
        const { data } = await apiClient.post('/patrocinadores/', fd, { headers: getAuthHeaders() });
        if (data?.patrocinador?.activo && data.patrocinador.id) {
          setPatrocinadoresActivos((prev) =>
            prev.includes(data.patrocinador.id) ? prev : [...prev, data.patrocinador.id]
          );
        }
        setMensajePat({ tipo: 'exito', texto: 'Patrocinador registrado.' });
      }

      await cargarPatrocinadoresAdmin();
      cerrarFormPatrocinador();
    } catch (error) {
      setMensajePat({ tipo: 'error', texto: extraerError(error, 'No se pudo guardar el patrocinador.') });
    } finally {
      setGuardandoPat(false);
    }
  };

  const toggleActivoPatrocinador = async (pat) => {
    setMensajePat({ tipo: '', texto: '' });
    try {
      await apiClient.patch(
        `/patrocinadores/${pat.id}/`,
        { activo: !pat.activo },
        { headers: getAuthHeaders() }
      );
      await cargarPatrocinadoresAdmin();
      setMensajePat({
        tipo: 'exito',
        texto: `«${pat.nombre}» ahora está ${!pat.activo ? 'activo' : 'inactivo'}.`,
      });
    } catch (error) {
      setMensajePat({ tipo: 'error', texto: extraerError(error, 'No se pudo cambiar el estado del patrocinador.') });
    }
  };

  const eliminarPatrocinador = async (pat) => {
    if (!window.confirm(`¿Eliminar permanentemente a «${pat.nombre}»?`)) return;
    setMensajePat({ tipo: '', texto: '' });
    try {
      await apiClient.delete(`/patrocinadores/${pat.id}/`, { headers: getAuthHeaders() });
      setPatrocinadoresActivos((prev) => prev.filter((id) => id !== pat.id));
      await cargarPatrocinadoresAdmin();
      setMensajePat({ tipo: 'exito', texto: `«${pat.nombre}» fue eliminado.` });
    } catch (error) {
      setMensajePat({ tipo: 'error', texto: extraerError(error, 'No se pudo eliminar el patrocinador.') });
    }
  };

  // Guardar Congreso (Crear o Editar)
  const handleSubmit = async (e) => {
    e.preventDefault();
    setMensaje({ tipo: '', texto: '' });

    if (modo === 'editar' && !congresoEditId) {
      setMensaje({ tipo: 'error', texto: 'Selecciona primero el congreso que deseas editar.' });
      return;
    }

    const tieneErroresArchivo = Object.values(erroresArchivo).some(Boolean);
    if (tieneErroresArchivo) {
      setMensaje({ tipo: 'error', texto: 'Corrige los archivos con formato o tamaño no válido antes de guardar.' });
      return;
    }

    const fechasCompletas = fechasAsignadas.filter((f) => f.fecha_inicio && f.fecha_fin);
    const fechasIncompletas = fechasAsignadas.some(
      (f) => (f.fecha_inicio && !f.fecha_fin) || (!f.fecha_inicio && f.fecha_fin)
    );
    if (fechasIncompletas) {
      setMensaje({ tipo: 'error', texto: 'Completa tanto la fecha de inicio como la de fin en cada plazo.' });
      return;
    }
    if (new Set(fechasCompletas.map((f) => f.id_fecha)).size !== fechasCompletas.length) {
      setMensaje({ tipo: 'error', texto: 'Hay tipos de fecha repetidos. Deja solo una fila por cada tipo de fecha.' });
      return;
    }

    const cuotasCompletas = cuotasAsignadas.filter((c) => c.importe !== '' && c.importe !== null);
    if (new Set(cuotasCompletas.map((c) => c.id_Cuota)).size !== cuotasCompletas.length) {
      setMensaje({ tipo: 'error', texto: 'Hay conceptos de cuota repetidos. Deja solo una fila por concepto.' });
      return;
    }

    setEnviando(true);
    try {
      const formData = new FormData();

      Object.entries(congreso).forEach(([key, val]) => {
        if (modo === 'editar') {
          if (key === 'contraseña_aplicacion' && val === '') return;
          formData.append(key, val ?? '');
        } else if (val !== '') {
          formData.append(key, val);
        }
      });

      Object.entries(archivosCongreso).forEach(([key, file]) => {
        if (file) formData.append(key, file);
      });

      formData.append('color_banner', normalizarHex(colorBanner));
      Object.entries(archivosPagina).forEach(([key, file]) => {
        if (file) formData.append(key, file);
      });

      if (modo === 'editar' && archivosAEliminar.length > 0) {
        formData.append('eliminar_archivos', JSON.stringify(archivosAEliminar));
      }

      formData.append('fechas', JSON.stringify(fechasCompletas));
      if (catActividades.length > 0) {
        formData.append(
          'actividades',
          JSON.stringify(
            catActividades.map((act) => ({
              id_actividad: act.id_actividad,
              activo: actividadesActivas.includes(act.id_actividad),
            }))
          )
        );
      }
      formData.append('cuotas', JSON.stringify(cuotasCompletas));
      formData.append('patrocinadores', JSON.stringify(patrocinadoresActivos));

      if (modo === 'editar') {
        const { data } = await apiClient.patch(`/congresos/${congresoEditId}/`, formData, {
          headers: getAuthHeaders(),
        });
        await cargarCongresos();
        await cargarCongresoParaEditar(String(data.congreso.id));
        setMensaje({
          tipo: 'exito',
          texto: `¡${data.congreso.nombre_congreso} (Edición ${data.congreso.edicion_congreso}) actualizado correctamente!`,
        });
      } else {
        const { data } = await apiClient.post('/congresos/crear/', formData, {
          headers: getAuthHeaders(),
        });
        await cargarCongresos();
        setMensaje({
          tipo: 'exito',
          texto: `¡${congreso.nombre_congreso} (Edición ${congreso.edicion_congreso}) registrado y publicado correctamente!`,
        });
        if (data?.id) {
          setModo('editar');
          await cargarCongresoParaEditar(String(data.id));
          setMensaje({
            tipo: 'exito',
            texto: `¡${congreso.nombre_congreso} (Edición ${congreso.edicion_congreso}) registrado y publicado correctamente!`,
          });
        }
      }
    } catch (error) {
      setMensaje({
        tipo: 'error',
        texto: extraerError(error, 'No se pudo guardar la edición del congreso.'),
      });
    } finally {
      setEnviando(false);
    }
  };

  return (
    <div className="rc-wrapper">
      <header className="rc-topbar">
        <div className="rc-topbar-inner">
          <div className="rc-brand">
            <span className="rc-brand-badge">UNAM · FESC</span>
            <strong>Panel de Administración</strong>
          </div>
          <a href="/" className="rc-back-link">
            ← Volver a la Landing Page
          </a>
        </div>
      </header>

      <main className="rc-container">
        <div className="rc-header">
          <span className="rc-eyebrow">Configuración de Edición</span>
          <h1>{modo === 'editar' ? 'Editar Congreso Existente' : 'Registrar Nuevo Congreso'}</h1>
          <p>
            Parametriza los datos institucionales, documentos oficiales, patrocinadores y la
            identidad visual que alimentan automáticamente la página principal.
          </p>
        </div>

        {/* Selector de modo: Crear vs Editar */}
        <section className="rc-mode-bar">
          <div className="rc-mode-tabs">
            <button
              type="button"
              className={`rc-mode-tab ${modo === 'crear' ? 'active' : ''}`}
              onClick={() => cambiarModo('crear')}
            >
              + Nuevo congreso
            </button>
            <button
              type="button"
              className={`rc-mode-tab ${modo === 'editar' ? 'active' : ''}`}
              onClick={() => cambiarModo('editar')}
            >
              ✎ Editar existente ({congresosDisponibles.length})
            </button>
          </div>

          {modo === 'editar' && (
            <div className="rc-mode-select">
              <select
                value={congresoEditId}
                onChange={(e) => cargarCongresoParaEditar(e.target.value)}
                disabled={cargandoEdicion}
              >
                <option value="">Selecciona una edición...</option>
                {congresosDisponibles.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.nombre_congreso} — Edición {item.edicion_congreso} ({item.modalidad_congreso})
                  </option>
                ))}
              </select>
            </div>
          )}
        </section>

        {avisoCatalogos && <div className="rc-alert rc-alert-warn">{avisoCatalogos}</div>}

        {/* Vista previa en vivo */}
        <section
          className="rc-live-preview"
          style={{
            backgroundColor: normalizarHex(colorBanner),
            backgroundImage: previewBanner
              ? `linear-gradient(rgba(0, 29, 51, 0.72), rgba(0, 29, 51, 0.72)), url(${previewBanner})`
              : 'none',
          }}
        >
          <div className="rc-preview-content">
            <span className="rc-preview-tag">
              Vista previa de portada · {congreso.modalidad_congreso}
            </span>
            <div className="rc-preview-title-row">
              {previewLogo && (
                <img src={previewLogo} alt="Logo Congreso" className="rc-preview-logo" />
              )}
              <div>
                <h2>
                  {congreso.nombre_congreso || 'CONING'}{' '}
                  {congreso.edicion_congreso ? `· Edición ${congreso.edicion_congreso}` : ''}
                </h2>
                <p>📍 {congreso.ubicacion_sede || 'Sede por definir'}</p>
              </div>
            </div>
          </div>
        </section>

        {mensaje.texto && (
          <div className={`rc-alert ${mensaje.tipo === 'exito' ? 'rc-alert-ok' : 'rc-alert-err'}`}>
            {mensaje.texto}
          </div>
        )}

        <form ref={formRef} onSubmit={handleSubmit} className="rc-form">
          {/* SECCIÓN 01: DATOS GENERALES */}
          <section className="rc-card">
            <div className="rc-card-head">
              <span className="rc-step">01</span>
              <div>
                <h3>Información General y Contacto</h3>
                <p>Datos base de la edición y canales de atención pública.</p>
              </div>
            </div>

            <div className="rc-grid-3">
              <div className="rc-field">
                <label>Nombre del Congreso *</label>
                <input
                  type="text"
                  name="nombre_congreso"
                  value={congreso.nombre_congreso}
                  onChange={handleCongresoChange}
                  placeholder="Ej. CONING"
                  required
                />
              </div>

              <div className="rc-field">
                <label>Número de Edición *</label>
                <input
                  type="number"
                  name="edicion_congreso"
                  value={congreso.edicion_congreso}
                  onChange={handleCongresoChange}
                  placeholder="Ej. 23"
                  min="1"
                  required
                />
              </div>

              <div className="rc-field">
                <label>Modalidad *</label>
                <select
                  name="modalidad_congreso"
                  value={congreso.modalidad_congreso}
                  onChange={handleCongresoChange}
                >
                  <option value="Presencial">Presencial</option>
                  <option value="Virtual">Virtual</option>
                  <option value="Híbrida">Híbrida</option>
                </select>
              </div>
            </div>

            <div className="rc-grid-2">
              <div className="rc-field">
                <label>Ubicación / Sede *</label>
                <input
                  type="text"
                  name="ubicacion_sede"
                  value={congreso.ubicacion_sede}
                  onChange={handleCongresoChange}
                  placeholder="Ej. Auditorio Jaime Torres Keller, FES Cuautitlán"
                  required
                />
              </div>

              <div className="rc-field">
                <label>ISSN de Publicación</label>
                <input
                  type="text"
                  name="issn"
                  value={congreso.issn}
                  onChange={handleCongresoChange}
                  placeholder="Ej. 2448-1234"
                />
              </div>
            </div>

            <div className="rc-grid-3">
              <div className="rc-field">
                <label>Correo de Contacto Público *</label>
                <input
                  type="email"
                  name="contacto_correo"
                  value={congreso.contacto_correo}
                  onChange={handleCongresoChange}
                  placeholder="contacto@coning.unam.mx"
                  required
                />
              </div>

              <div className="rc-field">
                <label>Teléfono de Contacto *</label>
                <input
                  type="tel"
                  name="contacto_telefono"
                  value={congreso.contacto_telefono}
                  onChange={handleCongresoChange}
                  placeholder="5556231234"
                  required
                />
              </div>

              <div className="rc-field">
                <label>URL de la Revista (Opcional)</label>
                <input
                  type="url"
                  name="url_revista"
                  value={congreso.url_revista}
                  onChange={handleCongresoChange}
                  placeholder="https://revista.unam.mx/..."
                />
              </div>
            </div>
          </section>

          {/* SECCIÓN 02: SMTP */}
          <section className="rc-card">
            <div className="rc-card-head">
              <span className="rc-step">02</span>
              <div>
                <h3>Servidor de Notificaciones (SMTP)</h3>
                <p>Credenciales para el envío automático de dictámenes, acuses y constancias.</p>
              </div>
            </div>

            <div className="rc-grid-2">
              <div className="rc-field">
                <label>Correo Oficial del Congreso *</label>
                <input
                  type="email"
                  name="correo_congreso"
                  value={congreso.correo_congreso}
                  onChange={handleCongresoChange}
                  placeholder="notificaciones.coning@gmail.com"
                  required
                />
              </div>

              <div className="rc-field">
                <label>
                  Contraseña de Aplicación {modo === 'crear' ? '*' : '(opcional al editar)'}
                </label>
                <div className="rc-pass-group">
                  <input
                    type={showPassword ? 'text' : 'password'}
                    name="contraseña_aplicacion"
                    value={congreso.contraseña_aplicacion}
                    onChange={handleCongresoChange}
                    placeholder={
                      modo === 'editar' && tieneContrasenaGuardada
                        ? 'Dejar vacío para conservar la actual'
                        : '••••••••••••••••'
                    }
                    required={modo === 'crear'}
                  />
                  <button
                    type="button"
                    className="rc-btn-ghost"
                    onClick={() => setShowPassword(!showPassword)}
                  >
                    {showPassword ? 'Ocultar' : 'Mostrar'}
                  </button>
                </div>
              </div>
            </div>
          </section>

          {/* SECCIÓN 03: DOCUMENTOS Y PLANTILLAS */}
          <section className="rc-card">
            <div className="rc-card-head">
              <span className="rc-step">03</span>
              <div>
                <h3>Documentos Oficiales y Plantillas</h3>
                <p>
                  Archivos descargables desde la landing page (la plantilla de constancia se
                  mantiene privada para uso interno).
                </p>
              </div>
            </div>

            <div className="rc-grid-3">
              {CAMPOS_CONGRESO_ARCHIVO.map((campo) => {
                const urlActual = urlsCongresoActuales[campo.name];
                const marcadoEliminar = archivosAEliminar.includes(campo.name);
                return (
                  <div className="rc-file-box" key={campo.name}>
                    <label>{campo.label}</label>
                    <input
                      type="file"
                      name={campo.name}
                      accept={campo.accept}
                      onChange={(e) => handleFileCongreso(e, campo)}
                    />
                    {erroresArchivo[campo.name] && (
                      <span className="rc-file-error">{erroresArchivo[campo.name]}</span>
                    )}
                    {urlActual && (
                      <div className="rc-file-meta">
                        <a
                          href={urlActual}
                          target="_blank"
                          rel="noreferrer"
                          className="rc-file-link"
                        >
                          Ver archivo actual ↗
                        </a>
                        <label className="rc-file-remove">
                          <input
                            type="checkbox"
                            checked={marcadoEliminar}
                            onChange={() => toggleEliminarArchivo(campo.name)}
                          />
                          <span>Quitar</span>
                        </label>
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          </section>

          {/* SECCIÓN 04: IDENTIDAD VISUAL (Pagina) */}
          <section className="rc-card">
            <div className="rc-card-head">
              <span className="rc-step">04</span>
              <div>
                <h3>Identidad Visual de la Landing Page</h3>
                <p>Parametrización gráfica de la edición (Tabla Página).</p>
              </div>
            </div>

            <div className="rc-color-row">
              <div className="rc-field">
                <label>Color Institucional del Banner (HEX)</label>
                <div className="rc-color-picker">
                  <input
                    type="color"
                    value={normalizarHex(colorBanner)}
                    onChange={(e) => setColorBanner(e.target.value)}
                  />
                  <input
                    type="text"
                    value={colorBanner}
                    onChange={(e) => setColorBanner(e.target.value)}
                    maxLength={7}
                  />
                </div>
              </div>
            </div>

            <div className="rc-grid-4">
              {CAMPOS_PAGINA_ARCHIVO.map((campo) => {
                const urlActual = urlsPaginaActuales[campo.name];
                const marcadoEliminar = archivosAEliminar.includes(campo.modelKey);
                return (
                  <div className="rc-file-box" key={campo.name}>
                    <label>{campo.label}</label>
                    <input
                      type="file"
                      name={campo.name}
                      accept={campo.accept}
                      onChange={(e) => handleFilePagina(e, campo)}
                    />
                    {erroresArchivo[campo.name] && (
                      <span className="rc-file-error">{erroresArchivo[campo.name]}</span>
                    )}
                    {urlActual && (
                      <div className="rc-file-meta">
                        <a
                          href={urlActual}
                          target="_blank"
                          rel="noreferrer"
                          className="rc-file-link"
                        >
                          Ver archivo actual ↗
                        </a>
                        <label className="rc-file-remove">
                          <input
                            type="checkbox"
                            checked={marcadoEliminar}
                            onChange={() => toggleEliminarArchivo(campo.modelKey)}
                          />
                          <span>Quitar</span>
                        </label>
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          </section>

          {/* SECCIÓN 05: FECHAS Y CUOTAS */}
          <section className="rc-card">
            <div className="rc-card-head">
              <span className="rc-step">05</span>
              <div>
                <h3>Cronograma de Fechas Importantes y Cuotas</h3>
                <p>Define los periodos operativos de recepción y los aranceles de inscripción.</p>
              </div>
            </div>

            <div className="rc-subblock">
              <div className="rc-subblock-header">
                <h4>Fechas Importantes</h4>
                <button
                  type="button"
                  className="rc-btn-secondary"
                  onClick={agregarFecha}
                  disabled={!catFechas.length}
                >
                  + Agregar fecha
                </button>
              </div>

              {fechasAsignadas.length === 0 && (
                <p className="rc-empty-note">Sin fechas asignadas. Usa «+ Agregar fecha» para añadir plazos.</p>
              )}

              {fechasAsignadas.map((item, idx) => (
                <div className="rc-dynamic-row" key={idx}>
                  <select
                    value={item.id_fecha}
                    onChange={(e) => actualizarFecha(idx, 'id_fecha', Number(e.target.value))}
                  >
                    {catFechas.map((cf) => (
                      <option key={cf.id_fechas} value={cf.id_fechas}>
                        {cf.nombre_fecha}
                      </option>
                    ))}
                  </select>
                  <input
                    type="date"
                    value={item.fecha_inicio}
                    onChange={(e) => actualizarFecha(idx, 'fecha_inicio', e.target.value)}
                    title="Fecha de inicio"
                  />
                  <input
                    type="date"
                    value={item.fecha_fin}
                    onChange={(e) => actualizarFecha(idx, 'fecha_fin', e.target.value)}
                    title="Fecha de cierre"
                  />
                  <button
                    type="button"
                    className="rc-btn-danger"
                    onClick={() => eliminarFecha(idx)}
                    title="Quitar fecha"
                  >
                    ✕
                  </button>
                </div>
              ))}
            </div>

            <hr className="rc-divider" />

            <div className="rc-subblock">
              <div className="rc-subblock-header">
                <h4>Cuotas de Inscripción (MXN)</h4>
                <button
                  type="button"
                  className="rc-btn-secondary"
                  onClick={agregarCuota}
                  disabled={!catCuotas.length}
                >
                  + Agregar cuota
                </button>
              </div>

              {cuotasAsignadas.length === 0 && (
                <p className="rc-empty-note">Sin cuotas asignadas. Usa «+ Agregar cuota» para añadir conceptos.</p>
              )}

              {cuotasAsignadas.map((item, idx) => (
                <div className="rc-dynamic-row rc-cuota-row" key={idx}>
                  <select
                    value={item.id_Cuota}
                    onChange={(e) => actualizarCuota(idx, 'id_Cuota', Number(e.target.value))}
                  >
                    {catCuotas.map((cc) => (
                      <option key={cc.id_cuota} value={cc.id_cuota}>
                        {cc.concepto_cuota}
                      </option>
                    ))}
                  </select>
                  <input
                    type="number"
                    min="0"
                    step="0.01"
                    placeholder="Importe ($ MXN)"
                    value={item.importe}
                    onChange={(e) => actualizarCuota(idx, 'importe', e.target.value)}
                  />
                  <button
                    type="button"
                    className="rc-btn-danger"
                    onClick={() => eliminarCuota(idx)}
                    title="Quitar cuota"
                  >
                    ✕
                  </button>
                </div>
              ))}
            </div>
          </section>

          {/* SECCIÓN 06: ACTIVIDADES Y GESTIÓN DE PATROCINADORES */}
          <section className="rc-card">
            <div className="rc-card-head">
              <span className="rc-step">06</span>
              <div>
                <h3>Actividades Habilitadas y Patrocinadores</h3>
                <p>
                  Selecciona las modalidades académicas y administra el catálogo completo de
                  patrocinadores visibles en la landing.
                </p>
              </div>
            </div>

            <div className="rc-check-group" style={{ marginBottom: '1.5rem' }}>
              <h4>Modalidades de Participación</h4>
              {catActividades.length === 0 ? (
                <p className="rc-empty-note">No hay actividades registradas en el catálogo.</p>
              ) : (
                <div className="rc-grid-2">
                  {catActividades.map((act) => (
                    <label key={act.id_actividad} className="rc-checkbox">
                      <input
                        type="checkbox"
                        checked={actividadesActivas.includes(act.id_actividad)}
                        onChange={() => toggleSeleccion(act.id_actividad, setActividadesActivas)}
                      />
                      <span>{act.nombre_actividad}</span>
                    </label>
                  ))}
                </div>
              )}
            </div>

            <hr className="rc-divider" />

            <div className="rc-subblock">
              <div className="rc-subblock-header">
                <h4>Patrocinadores Institucionales</h4>
                <button
                  type="button"
                  className="rc-btn-secondary"
                  onClick={abrirNuevoPatrocinador}
                >
                  + Nuevo patrocinador
                </button>
              </div>

              {mensajePat.texto && (
                <div className={`rc-alert ${mensajePat.tipo === 'exito' ? 'rc-alert-ok' : 'rc-alert-err'}`}>
                  {mensajePat.texto}
                </div>
              )}

              {mostrarFormPatrocinador && (
                <div className="rc-sponsor-editor">
                  <h5>{formPat.id ? 'Editar patrocinador' : 'Registrar patrocinador'}</h5>
                  <div className="rc-grid-2">
                    <div className="rc-field">
                      <label>Nombre *</label>
                      <input
                        type="text"
                        value={formPat.nombre}
                        onChange={(e) => setFormPat((prev) => ({ ...prev, nombre: e.target.value }))}
                        placeholder="Ej. Proyecto PAPIME PE101226"
                      />
                    </div>
                    <div className="rc-field">
                      <label>Tipo de patrocinador *</label>
                      <select
                        value={formPat.tipo}
                        onChange={(e) =>
                          setFormPat((prev) => ({ ...prev, tipo: e.target.value ? Number(e.target.value) : '' }))
                        }
                      >
                        <option value="">Selecciona un tipo...</option>
                        {catTiposPatrocinador.map((t) => (
                          <option key={t.id} value={t.id}>
                            {t.nombre}
                          </option>
                        ))}
                      </select>
                    </div>
                  </div>

                  <div className="rc-tipo-inline">
                    <input
                      type="text"
                      value={nuevoTipoNombre}
                      onChange={(e) => setNuevoTipoNombre(e.target.value)}
                      placeholder="¿Falta una categoría? Ej. Proyecto académico"
                    />
                    <button
                      type="button"
                      className="rc-btn-secondary"
                      onClick={crearTipoPatrocinador}
                      disabled={guardandoTipo || !nuevoTipoNombre.trim()}
                    >
                      {guardandoTipo ? 'Creando...' : '+ Crear tipo'}
                    </button>
                  </div>

                  <div className="rc-grid-2" style={{ alignItems: 'center', marginTop: '0.85rem' }}>
                    <div className="rc-file-box">
                      <label>Logotipo (JPG / JPEG / PNG, máx. 2 MB)</label>
                      <input
                        type="file"
                        accept=".jpg,.jpeg,.png"
                        onChange={handleLogoPatrocinador}
                      />
                      {previewLogoPat && (
                        <div className="rc-file-meta">
                          <img src={previewLogoPat} alt="Vista previa" className="rc-sponsor-preview-img" />
                          {formPat.logoActualUrl && !formPat.logo && (
                            <label className="rc-file-remove">
                              <input
                                type="checkbox"
                                checked={formPat.eliminarLogo}
                                onChange={(e) =>
                                  setFormPat((prev) => ({ ...prev, eliminarLogo: e.target.checked }))
                                }
                              />
                              <span>Quitar logo actual</span>
                            </label>
                          )}
                        </div>
                      )}
                    </div>

                    <label className="rc-checkbox">
                      <input
                        type="checkbox"
                        checked={formPat.activo}
                        onChange={(e) => setFormPat((prev) => ({ ...prev, activo: e.target.checked }))}
                      />
                      <span>Activo (visible en la landing pública si está vinculado)</span>
                    </label>
                  </div>

                  <div className="rc-actions" style={{ marginTop: '1rem' }}>
                    <button type="button" className="rc-btn-secondary" onClick={cerrarFormPatrocinador}>
                      Cancelar
                    </button>
                    <button
                      type="button"
                      className="rc-btn-primary"
                      onClick={guardarPatrocinador}
                      disabled={guardandoPat}
                    >
                      {guardandoPat ? 'Guardando...' : formPat.id ? 'Guardar cambios' : 'Crear patrocinador'}
                    </button>
                  </div>
                </div>
              )}

              {patrocinadoresLista.length === 0 ? (
                <p className="rc-empty-note">No hay patrocinadores registrados aún.</p>
              ) : (
                <div className="rc-sponsor-list">
                  {patrocinadoresLista.map((pat) => {
                    const seleccionado = patrocinadoresActivos.includes(pat.id);
                    return (
                      <div
                        key={pat.id}
                        className={`rc-sponsor-item ${pat.activo ? '' : 'is-inactive'}`}
                      >
                        <input
                          type="checkbox"
                          checked={seleccionado}
                          onChange={() => toggleSeleccion(pat.id, setPatrocinadoresActivos)}
                          title="Incluir en esta edición del congreso"
                        />
                        <div className="rc-sponsor-thumb">
                          {pat.logo ? (
                            <img src={pat.logo} alt={pat.nombre} />
                          ) : (
                            <span>{(pat.nombre || '?').slice(0, 2).toUpperCase()}</span>
                          )}
                        </div>
                        <div className="rc-sponsor-info">
                          <strong>{pat.nombre}</strong>
                          <div className="rc-sponsor-badges">
                            {pat.tipo_nombre && <span className="rc-badge-type">{pat.tipo_nombre}</span>}
                            <span className={pat.activo ? 'rc-badge-active' : 'rc-badge-inactive'}>
                              {pat.activo ? 'Activo' : 'Inactivo'}
                            </span>
                          </div>
                        </div>
                        <div className="rc-sponsor-actions">
                          <button
                            type="button"
                            className="rc-btn-xs"
                            onClick={() => abrirEditarPatrocinador(pat)}
                          >
                            Editar
                          </button>
                          <button
                            type="button"
                            className="rc-btn-xs"
                            onClick={() => toggleActivoPatrocinador(pat)}
                          >
                            {pat.activo ? 'Desactivar' : 'Activar'}
                          </button>
                          <button
                            type="button"
                            className="rc-btn-xs rc-btn-xs-danger"
                            onClick={() => eliminarPatrocinador(pat)}
                          >
                            Eliminar
                          </button>
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          </section>

          <div className="rc-actions">
            <button type="button" className="rc-btn-secondary" onClick={() => window.history.back()}>
              Cancelar
            </button>
            <button
              type="submit"
              className="rc-btn-primary"
              disabled={enviando || cargandoEdicion}
            >
              {enviando
                ? 'Guardando...'
                : modo === 'editar'
                  ? 'Guardar Cambios del Congreso'
                  : 'Registrar y Publicar Congreso'}
            </button>
          </div>
        </form>
      </main>
    </div>
  );
}