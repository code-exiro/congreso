import { useEffect, useMemo, useRef, useState } from 'react';
import apiClient from '../../shared/api/apiClient';
import './registrarcongreso.css';

const CONGRESO_INICIAL = {
  nombre_congreso: '',
  edicion_congreso: '',
  modalidad_congreso: '',
  ubicacion_sede: '',
  issn: '',
  url_revista: '',
  contacto_correo: '',
  contacto_telefono: '',
  correo_congreso: '',
  contrasena_aplicacion: '',
};

const ARCHIVOS_CONGRESO = [
  ['convocatoria', 'Convocatoria Oficial (PDF)', '.pdf'],
  ['aviso_privacidad', 'Aviso de Privacidad (PDF)', '.pdf'],
  ['terminos_condiciones', 'Términos y Condiciones (PDF)', '.pdf'],
  ['plantilla_extenso', 'Plantilla de Extenso', '.doc,.docx'],
  ['plantilla_constancia', 'Plantilla de Constancia', '.pdf,.doc,.docx,.png'],
  ['plantilla_fondo_videoponencia', 'Plantilla de fondo para videoponencia', '.pdf,.jpg,.jpeg,.png'],
  ['plantilla_presentacion', 'Plantilla de presentación', '.pdf,.ppt,.pptx'],
  ['plantilla_autores', 'Plantilla para autores', '.pdf,.doc,.docx'],
  ['qr_congreso', 'Código QR del Congreso (Opcional)', '.png,.jpg,.jpeg'],
];

const ARCHIVOS_PAGINA = [
  ['banner', 'Banner Principal (JPG/PNG)', 'image/*'],
  ['cartel', 'Cartel Promocional (JPG/PNG)', 'image/*'],
  ['logo_congreso', 'Logo del Congreso (JPG/PNG)', 'image/*'],
  ['logo_departamento', 'Logo del Departamento (JPG/PNG)', 'image/*'],
  ['programa', 'Programa General Completo (PDF)', '.pdf'],
  ['programa_vista_previa', 'Imagen de vista previa del programa (JPG/JPEG)', '.jpg,.jpeg'],
  ['imagen_login', 'Imagen Inicio de Sesión', 'image/*'],
  ['imagen_contrasena', 'Imagen Recuperar Contraseña', 'image/*'],
  ['imagen_crear_cuenta', 'Imagen Crear Cuenta', 'image/*'],
];

const TOKEN = () => localStorage.getItem('access_token') || '';

function FileInput({ name, label, accept, file, currentUrl, onChange, required = false }) {
  return (
    <div className="rc-file-box">
      <label>{label}{required ? ' *' : ''}</label>
      {currentUrl && (
        <a className="rc-current-file" href={currentUrl} target="_blank" rel="noreferrer">
          Ver archivo actual
        </a>
      )}
      {file && <small className="rc-hint">Seleccionado: {file.name}</small>}
      <input
        type="file"
        name={name}
        accept={accept}
        onChange={(event) => onChange(name, event.target.files?.[0] || null)}
        required={required}
      />
    </div>
  );
}

export default function RegistrarCongresoPage() {
  const [modo, setModo] = useState('crear');
  const [mostrarSelector, setMostrarSelector] = useState(false);
  const [congresos, setCongresos] = useState([]);
  const [congresoId, setCongresoId] = useState(''); // ID del registro que está cargado en el formulario
  const [congresoASeleccionar, setCongresoASeleccionar] = useState('');
  const [congreso, setCongreso] = useState(CONGRESO_INICIAL);
  const [archivosCongreso, setArchivosCongreso] = useState({});
  const [archivosPagina, setArchivosPagina] = useState({});
  const [archivosActualesCongreso, setArchivosActualesCongreso] = useState({});
  const [archivosActualesPagina, setArchivosActualesPagina] = useState({});
  const [fileInputVersion, setFileInputVersion] = useState(0);
  const [colorBanner, setColorBanner] = useState('#002B49');
  const [previewBanner, setPreviewBanner] = useState('');
  const [previewLogo, setPreviewLogo] = useState('');
  const [catFechas, setCatFechas] = useState([]);
  const [catCuotas, setCatCuotas] = useState([]);
  const [conceptoEnEdicion, setConceptoEnEdicion] = useState(null);
  const [catPatrocinadores, setCatPatrocinadores] = useState([]);
  const [fechasAsignadas, setFechasAsignadas] = useState([]);
  const [cuotasAsignadas, setCuotasAsignadas] = useState([]);
  const [patrocinadoresActivos, setPatrocinadoresActivos] = useState([]);
  const [nuevoPatrocinador, setNuevoPatrocinador] = useState({ nombre: '', tipo: 'Institucional', logo: null });
  const [showPassword, setShowPassword] = useState(false);
  const [enviando, setEnviando] = useState(false);
  const [cargando, setCargando] = useState(false);
  const [mensaje, setMensaje] = useState({ tipo: '', texto: '' });
  const mensajeRef = useRef(null);
  const mensajeScrollPendiente = useRef(false);

  const congresoSeleccionado = useMemo(
    () => congresos.find((item) => String(item.id) === String(congresoASeleccionar)),
    [congresos, congresoASeleccionar],
  );

  const cargarCatalogos = async () => {
    const { data } = await apiClient.get('/catalogos-congreso/');
    setCatFechas(data.fechas || []);
    setCatCuotas(data.cuotas || []);
    setCatPatrocinadores(data.patrocinadores || []);
    setFechasAsignadas((actuales) => actuales.length ? actuales : (data.fechas || []).map((f) => ({
      id_fecha: f.id_fechas, fecha_inicio: '', fecha_fin: '',
    })));
  };

  const cargarListaCongresos = async () => {
    const { data } = await apiClient.get('/congresos/', { headers: { Authorization: `Bearer ${TOKEN()}` } });
    setCongresos(data || []);
  };

  useEffect(() => {
    Promise.all([cargarCatalogos(), cargarListaCongresos()]).catch((error) => {
      setMensaje({ tipo: 'error', texto: error?.response?.data?.detail || 'No fue posible cargar los catálogos y congresos.' });
    });
  }, []);

  const mostrarResultadoOperacion = (tipo, texto) => {
    mensajeScrollPendiente.current = true;
    setMensaje({ tipo, texto });
  };

  useEffect(() => {
    if (!mensaje.texto || !mensajeScrollPendiente.current) return;
    mensajeScrollPendiente.current = false;
    window.requestAnimationFrame(() => {
      mensajeRef.current?.scrollIntoView({ behavior: 'smooth', block: 'center' });
    });
  }, [mensaje]);

  const resetFormulario = () => {
    setModo('crear');
    setCongresoId('');
    setCongresoASeleccionar('');
    setCongreso({ ...CONGRESO_INICIAL });
    setArchivosCongreso({});
    setArchivosPagina({});
    setArchivosActualesCongreso({});
    setArchivosActualesPagina({});
    setFileInputVersion((version) => version + 1);
    setColorBanner('#002B49');
    setPreviewBanner('');
    setPreviewLogo('');
    setFechasAsignadas(catFechas.map((f) => ({ id_fecha: f.id_fechas, fecha_inicio: '', fecha_fin: '' })));
    setCuotasAsignadas([]);
    setPatrocinadoresActivos([]);
    setMensaje({ tipo: '', texto: '' });
  };

  const cargarCongreso = async (id) => {
    if (!id) return;
    setCargando(true);
    setMensaje({ tipo: '', texto: '' });
    try {
      const { data } = await apiClient.get(`/congresos/${id}/`, { headers: { Authorization: `Bearer ${TOKEN()}` } });
      setModo('editar');
      setCongresoId(String(id));
      setCongresoASeleccionar(String(id));
      setArchivosCongreso({});
      setArchivosPagina({});
      setFileInputVersion((version) => version + 1);
      setCongreso({
        ...CONGRESO_INICIAL,
        ...data,
        contrasena_aplicacion: data.contrasena_aplicacion || '',
      });
      const currentFiles = {};
      ARCHIVOS_CONGRESO.forEach(([field]) => { currentFiles[field] = data[field] || ''; });
      setArchivosActualesCongreso(currentFiles);
      const currentPageFiles = {};
      ARCHIVOS_PAGINA.forEach(([field]) => { currentPageFiles[field] = data.pagina?.[field] || ''; });
      setArchivosActualesPagina(currentPageFiles);
      setColorBanner(data.pagina?.color_banner || '#002B49');
      setPreviewBanner(data.pagina?.banner || '');
      setPreviewLogo(data.pagina?.logo_congreso || '');
      setFechasAsignadas(data.fechas || []);
      setCuotasAsignadas(data.cuotas || []);
      setPatrocinadoresActivos((data.patrocinadores || []).filter((p) => p.activo).map((p) => p.id));
      setMensaje({ tipo: 'exito', texto: `Se cargó ${data.nombre_congreso} · edición ${data.edicion_congreso}.` });
    } catch (error) {
      setMensaje({ tipo: 'error', texto: error?.response?.data?.detail || 'No fue posible cargar el congreso seleccionado.' });
    } finally {
      setCargando(false);
    }
  };

  const handleCongresoChange = (event) => {
    const { name, value } = event.target;
    setCongreso((prev) => ({ ...prev, [name]: value }));
  };

  const handleFileCongreso = (name, file) => setArchivosCongreso((prev) => ({ ...prev, [name]: file }));

  const handleFilePagina = (name, file) => {
    setArchivosPagina((prev) => ({ ...prev, [name]: file }));
    if (name === 'banner' && file) setPreviewBanner(URL.createObjectURL(file));
    if (name === 'logo_congreso' && file) setPreviewLogo(URL.createObjectURL(file));
  };

  const agregarFecha = () => setFechasAsignadas((prev) => [
    ...prev, { id_fecha: catFechas[0]?.id_fechas || '', fecha_inicio: '', fecha_fin: '' },
  ]);
  const actualizarFecha = (index, campo, valor) => setFechasAsignadas((prev) => prev.map((item, i) => (
    i === index ? { ...item, [campo]: valor } : item
  )));
  const eliminarFecha = (index) => setFechasAsignadas((prev) => prev.filter((_, i) => i !== index));

  const agregarCuota = () => {
    if (!catCuotas.length) {
      setMensaje({ tipo: 'error', texto: 'No hay conceptos en el catálogo. Utiliza «Agregar concepto nuevo» para registrar uno.' });
      return;
    }
    setCuotasAsignadas((prev) => [
      ...prev, { id_Cuota: catCuotas[0].id_cuota, importe: '' },
    ]);
  };
  const agregarConceptoCuota = () => setCuotasAsignadas((prev) => [
    ...prev, { nuevoConcepto: true, concepto_cuota: '', importe: '' },
  ]);
  const iniciarEdicionConceptoCuota = (concepto) => setConceptoEnEdicion({
    id: concepto.id_cuota,
    nombre: concepto.concepto_cuota,
  });

  const guardarEdicionConceptoCuota = async () => {
    if (!conceptoEnEdicion) return;
    const nombre = conceptoEnEdicion.nombre.trim();
    if (!nombre) {
      setMensaje({ tipo: 'error', texto: 'Escribe un nombre para el concepto de cuota.' });
      return;
    }

    try {
      const { data } = await apiClient.patch(
        `/conceptos-cuota/${conceptoEnEdicion.id}/`,
        { nombre },
        { headers: { Authorization: `Bearer ${TOKEN()}` } },
      );
      setCatCuotas((prev) => prev.map((item) => (
        item.id_cuota === data.id_cuota
          ? { ...item, concepto_cuota: data.concepto_cuota }
          : item
      )));
      setConceptoEnEdicion(null);
      setMensaje({ tipo: 'exito', texto: `El concepto «${data.concepto_cuota}» se modificó correctamente.` });
    } catch (error) {
      setMensaje({ tipo: 'error', texto: error?.response?.data?.detail || 'No se pudo modificar el concepto de cuota.' });
    }
  };

  const eliminarConceptoCuota = async (concepto) => {
    const confirmar = window.confirm(
      `¿Eliminar el concepto «${concepto.concepto_cuota}» del catálogo? Solo se puede eliminar si no está asociado a cuotas de congresos.`,
    );
    if (!confirmar) return;

    try {
      await apiClient.delete(`/conceptos-cuota/${concepto.id_cuota}/`, {
        headers: { Authorization: `Bearer ${TOKEN()}` },
      });
      setCatCuotas((prev) => prev.filter((item) => item.id_cuota !== concepto.id_cuota));
      setCuotasAsignadas((prev) => prev.filter((item) => (
        item.nuevoConcepto || Number(item.id_Cuota) !== Number(concepto.id_cuota)
      )));
      if (conceptoEnEdicion?.id === concepto.id_cuota) setConceptoEnEdicion(null);
      setMensaje({ tipo: 'exito', texto: `El concepto «${concepto.concepto_cuota}» se eliminó del catálogo.` });
    } catch (error) {
      setMensaje({ tipo: 'error', texto: error?.response?.data?.detail || 'No se pudo eliminar el concepto de cuota.' });
    }
  };
  const actualizarCuota = (index, campo, valor) => setCuotasAsignadas((prev) => prev.map((item, i) => (
    i === index ? { ...item, [campo]: valor } : item
  )));
  const eliminarCuota = (index) => setCuotasAsignadas((prev) => prev.filter((_, i) => i !== index));

  const togglePatrocinador = (id) => setPatrocinadoresActivos((prev) => (
    prev.includes(id) ? prev.filter((value) => value !== id) : [...prev, id]
  ));

  const crearPatrocinador = async () => {
    if (!nuevoPatrocinador.nombre.trim()) return;
    const body = new FormData();
    body.append('nombre', nuevoPatrocinador.nombre.trim());
    body.append('tipo', nuevoPatrocinador.tipo.trim() || 'General');
    if (nuevoPatrocinador.logo) body.append('logo', nuevoPatrocinador.logo);
    try {
      const { data } = await apiClient.post('/patrocinadores/', body, {
        headers: { Authorization: `Bearer ${TOKEN()}` },
      });
      const option = {
        id_patrocinador: data.id_patrocinador,
        nombre_patrocinador: data.nombre_patrocinador,
        tipo: data.tipo || nuevoPatrocinador.tipo,
        logo: data.logo,
        logoFile: null,
      };
      setCatPatrocinadores((prev) => [...prev.filter((p) => p.id_patrocinador !== option.id_patrocinador), option]);
      setPatrocinadoresActivos((prev) => [...new Set([...prev, option.id_patrocinador])]);
      setNuevoPatrocinador({ nombre: '', tipo: 'Institucional', logo: null });
      setMensaje({ tipo: 'exito', texto: 'Patrocinador creado. Quedó seleccionado para este congreso.' });
    } catch (error) {
      setMensaje({ tipo: 'error', texto: error?.response?.data?.detail || 'No se pudo crear el patrocinador.' });
    }
  };


  const actualizarPatrocinadorLocal = (id, cambios) => {
    setCatPatrocinadores((prev) => prev.map((item) => (
      item.id_patrocinador === id ? { ...item, ...cambios } : item
    )));
  };

  const guardarCambiosPatrocinador = async (patrocinador) => {
    const body = new FormData();
    body.append('nombre', (patrocinador.nombre_patrocinador || '').trim());
    body.append('tipo', (patrocinador.tipo || 'General').trim() || 'General');
    if (patrocinador.logoFile) body.append('logo', patrocinador.logoFile);
    try {
      const { data } = await apiClient.patch(`/patrocinadores/${patrocinador.id_patrocinador}/`, body, {
        headers: { Authorization: `Bearer ${TOKEN()}` },
      });
      actualizarPatrocinadorLocal(patrocinador.id_patrocinador, {
        nombre_patrocinador: data.nombre, tipo: data.tipo, logo: data.logo, logoFile: null,
      });
      setMensaje({ tipo: 'exito', texto: `Patrocinador "${data.nombre}" actualizado correctamente.` });
    } catch (error) {
      setMensaje({ tipo: 'error', texto: error?.response?.data?.detail || 'No se pudieron guardar los cambios del patrocinador.' });
    }
  };

  const eliminarPatrocinador = async (patrocinador) => {
    const nombre = patrocinador.nombre_patrocinador || 'este patrocinador';
    const confirmar = window.confirm(
      `¿Eliminar permanentemente a "${nombre}"? También se quitará de todas las ediciones del congreso. Esta acción no se puede deshacer.`,
    );
    if (!confirmar) return;

    try {
      await apiClient.delete(`/patrocinadores/${patrocinador.id_patrocinador}/`, {
        headers: { Authorization: `Bearer ${TOKEN()}` },
      });
      setCatPatrocinadores((prev) => prev.filter((item) => item.id_patrocinador !== patrocinador.id_patrocinador));
      setPatrocinadoresActivos((prev) => prev.filter((id) => id !== patrocinador.id_patrocinador));
      setMensaje({ tipo: 'exito', texto: `El patrocinador "${nombre}" se eliminó permanentemente.` });
    } catch (error) {
      setMensaje({ tipo: 'error', texto: error?.response?.data?.detail || 'No se pudo eliminar el patrocinador.' });
    }
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setEnviando(true);
    setMensaje({ tipo: '', texto: '' });
    try {
      const formData = new FormData();
      Object.entries(congreso).forEach(([key, value]) => {
        if (key === 'pagina' || key === 'fechas' || key === 'cuotas' || key === 'patrocinadores') return;
        if (ARCHIVOS_CONGRESO.some(([field]) => field === key)) return;
        if (key === 'contrasena_aplicacion' && modo === 'editar' && !value) return;
        formData.append(key, value ?? '');
      });
      Object.entries(archivosCongreso).forEach(([key, file]) => { if (file) formData.append(key, file); });
      formData.append('color_banner', colorBanner || '');
      Object.entries(archivosPagina).forEach(([key, file]) => { if (file) formData.append(key, file); });
      formData.append('fechas', JSON.stringify(fechasAsignadas.filter((f) => f.fecha_inicio && f.fecha_fin)));
      const cuotasPayload = cuotasAsignadas
        .filter((item) => item.importe !== '' && (
          item.nuevoConcepto ? Boolean((item.concepto_cuota || '').trim()) : Boolean(item.id_Cuota)
        ))
        .map((item) => item.nuevoConcepto
          ? { nuevo_concepto: item.concepto_cuota.trim(), importe: item.importe }
          : { id_Cuota: item.id_Cuota, importe: item.importe });
      formData.append('cuotas', JSON.stringify(cuotasPayload));
      formData.append('patrocinadores', JSON.stringify(patrocinadoresActivos.map((id) => ({ id, activo: true }))));

      const config = { headers: { Authorization: `Bearer ${TOKEN()}` } };
      const response = modo === 'editar'
        ? await apiClient.patch(`/congresos/${congresoId}/`, formData, config)
        : await apiClient.post('/congresos/crear/', formData, config);
      const idGuardado = response.data.id || congresoId;
      const mensajeExito = modo === 'editar'
        ? `¡${congreso.nombre_congreso} (Edición ${congreso.edicion_congreso}) actualizado correctamente!`
        : `¡${congreso.nombre_congreso} (Edición ${congreso.edicion_congreso}) registrado y publicado correctamente!`;
      if (modo === 'crear') {
        await cargarListaCongresos();
        setCongresoASeleccionar(String(idGuardado));
        await cargarCongreso(idGuardado);
      } else {
        await cargarListaCongresos();
        await cargarCongreso(congresoId);
      }
      // Actualiza el catálogo para que los conceptos personalizados recién
      // creados puedan reutilizarse de inmediato en otra cuota de esta edición.
      await cargarCatalogos();
      mostrarResultadoOperacion('exito', mensajeExito);
    } catch (error) {
      mostrarResultadoOperacion('error', error?.response?.data?.detail || 'No se pudo guardar el congreso.');
    } finally {
      setEnviando(false);
    }
  };

  const eliminarCongreso = async () => {
    const idAEliminar = congresoASeleccionar;
    if (!idAEliminar || !window.confirm(`¿Eliminar ${congresoSeleccionado?.etiqueta || 'este congreso'}? Esta acción no se puede deshacer.`)) return;
    setEnviando(true);
    try {
      await apiClient.delete(`/congresos/${idAEliminar}/`, { headers: { Authorization: `Bearer ${TOKEN()}` } });
      await cargarListaCongresos();
      resetFormulario();
      mostrarResultadoOperacion('exito', 'El congreso se eliminó correctamente.');
    } catch (error) {
      mostrarResultadoOperacion('error', error?.response?.data?.detail || 'No se pudo eliminar el congreso.');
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
          <a href="/landing" className="rc-back-link">← Volver a la Landing Page</a>
        </div>
      </header>

      <main className="rc-container">
        <div className="rc-header">
          <span className="rc-eyebrow">Configuración de Edición</span>
          <h1>{modo === 'editar' ? 'Modificar Congreso' : 'Registrar Nuevo Congreso'}</h1>
          <p>Parametriza los datos institucionales, documentos oficiales, patrocinadores e identidad visual de cada edición.</p>
        </div>

        <section className="rc-card rc-manage-card">
          <div className="rc-card-head">
            <span className="rc-step">00</span>
            <div>
              <h3>Administrar congresos existentes</h3>
              <p>Selecciona una edición para cargar sus datos y documentos, modificarla o eliminarla.</p>
            </div>
          </div>
          <div className="rc-actions rc-manage-actions">
            <button type="button" className="rc-btn-secondary" onClick={resetFormulario}>Registrar nuevo congreso</button>
            <button type="button" className="rc-btn-secondary" onClick={() => setMostrarSelector((value) => !value)}>
              {mostrarSelector ? 'Ocultar congresos' : 'Modificar / eliminar congreso'}
            </button>
          </div>
          {mostrarSelector && (
            <div className="rc-existing-picker">
              <select value={congresoASeleccionar} onChange={(event) => setCongresoASeleccionar(event.target.value)}>
                <option value="">Selecciona un congreso...</option>
                {congresos.map((item) => <option key={item.id} value={item.id}>{item.etiqueta}{item.vigente ? ' · vigente' : ''}</option>)}
              </select>
              <button type="button" className="rc-btn-primary" disabled={!congresoASeleccionar || cargando} onClick={() => cargarCongreso(congresoASeleccionar)}>
                {cargando ? 'Cargando...' : 'Cargar para modificar'}
              </button>
              <button type="button" className="rc-btn-danger" disabled={!congresoASeleccionar || enviando} onClick={eliminarCongreso}>Eliminar congreso</button>
            </div>
          )}
        </section>

        <section
          className="rc-live-preview"
          style={{
            backgroundColor: colorBanner,
            backgroundImage: previewBanner ? `linear-gradient(rgba(0, 29, 51, 0.72), rgba(0, 29, 51, 0.72)), url(${previewBanner})` : 'none',
          }}
        >
          <div className="rc-preview-content">
            <span className="rc-preview-tag">Vista previa de portada · {congreso.modalidad_congreso || ''}</span>
            <div className="rc-preview-title-row">
              {previewLogo && <img src={previewLogo} alt="Logo Congreso" className="rc-preview-logo" />}
              <div>
                <h2>{congreso.nombre_congreso || ''} {congreso.edicion_congreso ? `· Edición ${congreso.edicion_congreso}` : ''}</h2>
                <p>{congreso.ubicacion_sede || ''}</p>
              </div>
            </div>
          </div>
        </section>

        {mensaje.texto && (
          <div
            ref={mensajeRef}
            className={`rc-alert ${mensaje.tipo === 'exito' ? 'rc-alert-ok' : 'rc-alert-err'}`}
            role={mensaje.tipo === 'exito' ? 'status' : 'alert'}
            tabIndex={-1}
            aria-live="polite"
          >
            {mensaje.texto}
          </div>
        )}

        <form onSubmit={handleSubmit} className="rc-form">
          <section className="rc-card">
            <div className="rc-card-head"><span className="rc-step">01</span><div><h3>Información General y Contacto</h3><p>Datos base de la edición y canales de atención pública.</p></div></div>
            <div className="rc-grid-3">
              <div className="rc-field"><label>Nombre del Congreso *</label><input type="text" name="nombre_congreso" value={congreso.nombre_congreso} onChange={handleCongresoChange} required /></div>
              <div className="rc-field"><label>Número de Edición *</label><input type="number" min="1" name="edicion_congreso" value={congreso.edicion_congreso} onChange={handleCongresoChange} required /></div>
              <div className="rc-field"><label>Modalidad *</label><select name="modalidad_congreso" value={congreso.modalidad_congreso} onChange={handleCongresoChange} required><option value="">Selecciona una modalidad</option><option value="Presencial">Presencial</option><option value="Online">Online</option><option value="Híbrido">Híbrido</option></select></div>
            </div>
            <div className="rc-grid-2">
              <div className="rc-field"><label>Ubicación / Sede</label><input type="text" name="ubicacion_sede" value={congreso.ubicacion_sede} onChange={handleCongresoChange} placeholder="Sede del congreso" /></div>
              <div className="rc-field"><label>ISSN de Publicación</label><input type="text" name="issn" value={congreso.issn || ''} onChange={handleCongresoChange} placeholder="0000-0000" /></div>
            </div>
            <div className="rc-grid-3">
              <div className="rc-field"><label>Correo de Contacto Público *</label><input type="email" name="contacto_correo" value={congreso.contacto_correo} onChange={handleCongresoChange} required /></div>
              <div className="rc-field"><label>Teléfono de Contacto *</label><input type="tel" name="contacto_telefono" value={congreso.contacto_telefono} onChange={handleCongresoChange} required /></div>
              <div className="rc-field"><label>URL de la Revista (Opcional)</label><input type="url" name="url_revista" value={congreso.url_revista || ''} onChange={handleCongresoChange} /></div>
            </div>
          </section>

          <section className="rc-card">
            <div className="rc-card-head"><span className="rc-step">02</span><div><h3>Servidor de Notificaciones (SMTP)</h3><p>Credenciales para el envío automático de dictámenes, acuses y constancias.</p></div></div>
            <div className="rc-grid-2">
              <div className="rc-field"><label>Correo Oficial del Congreso *</label><input type="email" name="correo_congreso" value={congreso.correo_congreso} onChange={handleCongresoChange} required /></div>
              <div className="rc-field"><label>Contraseña de Aplicación {modo === 'crear' ? '*' : ''}</label><div className="rc-pass-group"><input type={showPassword ? 'text' : 'password'} name="contrasena_aplicacion" value={congreso.contrasena_aplicacion} onChange={handleCongresoChange} placeholder={modo === 'editar' ? 'Dejar en blanco para conservar la actual' : 'Contraseña de aplicación'} required={modo === 'crear'} /><button type="button" className="rc-btn-ghost" onClick={() => setShowPassword((value) => !value)}>{showPassword ? 'Ocultar' : 'Mostrar'}</button></div></div>
            </div>
          </section>

          <section className="rc-card">
            <div className="rc-card-head"><span className="rc-step">03</span><div><h3>Documentos Oficiales y Plantillas</h3><p>Los archivos existentes se muestran al editar; solo selecciona un archivo cuando quieras reemplazarlo.</p></div></div>
            <div className="rc-grid-3">
              {ARCHIVOS_CONGRESO.map(([field, label, accept]) => (
                <FileInput key={`${fileInputVersion}-${field}`} name={field} label={label} accept={accept} file={archivosCongreso[field]} currentUrl={archivosActualesCongreso[field]} onChange={handleFileCongreso} />
              ))}
            </div>
          </section>

          <section className="rc-card">
            <div className="rc-card-head"><span className="rc-step">04</span><div><h3>Identidad Visual y Programa General</h3><p>Archivos gráficos de la landing y documentos del programa de la edición.</p></div></div>
            <div className="rc-color-row"><div className="rc-field"><label>Color Institucional del Banner</label><div className="rc-color-picker"><input type="color" value={colorBanner} onChange={(event) => setColorBanner(event.target.value)} /><input type="text" value={colorBanner} onChange={(event) => setColorBanner(event.target.value)} maxLength={7} /></div></div></div>
            <div className="rc-grid-4">
              {ARCHIVOS_PAGINA.map(([field, label, accept]) => (
                <FileInput key={`${fileInputVersion}-${field}`} name={field} label={label} accept={accept} file={archivosPagina[field]} currentUrl={archivosActualesPagina[field]} onChange={handleFilePagina} required={(field === 'programa' || field === 'programa_vista_previa') && (modo === 'crear' || !archivosActualesPagina[field])} />
              ))}
            </div>
          </section>

          <section className="rc-card">
            <div className="rc-card-head"><span className="rc-step">05</span><div><h3>Cronograma de Fechas Importantes y Cuotas</h3><p>Define los periodos operativos de recepción y los aranceles de inscripción.</p></div></div>
            <div className="rc-subblock">
              <div className="rc-subblock-header"><h4>Fechas Importantes</h4><button type="button" className="rc-btn-secondary" onClick={agregarFecha}>+ Agregar fecha</button></div>
              {fechasAsignadas.map((item, index) => (
                <div className="rc-dynamic-row" key={`${item.id_fecha}-${index}`}>
                  <select value={item.id_fecha} onChange={(event) => actualizarFecha(index, 'id_fecha', Number(event.target.value))}>
                    {catFechas.map((fecha) => <option key={fecha.id_fechas} value={fecha.id_fechas}>{fecha.nombre_fecha}</option>)}
                  </select>
                  <input type="date" value={item.fecha_inicio || ''} onChange={(event) => actualizarFecha(index, 'fecha_inicio', event.target.value)} title="Fecha de inicio" />
                  <input type="date" value={item.fecha_fin || ''} onChange={(event) => actualizarFecha(index, 'fecha_fin', event.target.value)} title="Fecha de cierre" />
                  <button type="button" className="rc-btn-danger" onClick={() => eliminarFecha(index)}>✕</button>
                </div>
              ))}
            </div>
            <hr className="rc-divider" />
            <div className="rc-subblock">
              <div className="rc-subblock-header">
                <h4>Cuotas de Inscripción (MXN)</h4>
                <div className="rc-subblock-actions">
                  <button type="button" className="rc-btn-secondary" onClick={agregarCuota}>+ Agregar cuota</button>
                  <button type="button" className="rc-btn-secondary rc-btn-outline-gold" onClick={agregarConceptoCuota}>+ Agregar concepto nuevo</button>
                </div>
              </div>
              <div className="rc-cuota-catalog-admin">
                <div className="rc-cuota-catalog-heading">
                  <strong>Administrar conceptos del catálogo</strong>
                  <span>Modifica nombres o elimina conceptos que todavía no estén vinculados a cuotas.</span>
                </div>
                {catCuotas.length ? (
                  <div className="rc-cuota-catalog-list">
                    {catCuotas.map((concepto) => {
                      const editando = conceptoEnEdicion?.id === concepto.id_cuota;
                      return (
                        <div className="rc-cuota-catalog-item" key={concepto.id_cuota}>
                          {editando ? (
                            <input
                              type="text"
                              maxLength={100}
                              value={conceptoEnEdicion.nombre}
                              aria-label={`Editar ${concepto.concepto_cuota}`}
                              onChange={(event) => setConceptoEnEdicion((prev) => ({ ...prev, nombre: event.target.value }))}
                            />
                          ) : (
                            <span className="rc-cuota-catalog-name">{concepto.concepto_cuota}</span>
                          )}
                          <div className="rc-cuota-catalog-actions">
                            {editando ? (
                              <>
                                <button type="button" className="rc-btn-secondary" onClick={guardarEdicionConceptoCuota}>Guardar</button>
                                <button type="button" className="rc-btn-ghost" onClick={() => setConceptoEnEdicion(null)}>Cancelar</button>
                              </>
                            ) : (
                              <button type="button" className="rc-btn-secondary" onClick={() => iniciarEdicionConceptoCuota(concepto)}>Modificar</button>
                            )}
                            <button
                              type="button"
                              className="rc-btn-danger rc-cuota-catalog-delete"
                              onClick={() => eliminarConceptoCuota(concepto)}
                              aria-label={`Eliminar concepto ${concepto.concepto_cuota}`}
                              title="Eliminar concepto del catálogo"
                            >✕</button>
                          </div>
                        </div>
                      );
                    })}
                  </div>
                ) : (
                  <p className="rc-hint">Todavía no hay conceptos registrados en el catálogo.</p>
                )}
              </div>
              {cuotasAsignadas.map((item, index) => (
                <div className={`rc-dynamic-row rc-cuota-row ${item.nuevoConcepto ? 'rc-cuota-row-custom' : ''}`} key={`${item.nuevoConcepto ? 'nuevo' : item.id_Cuota}-${index}`}>
                  {item.nuevoConcepto ? (
                    <input
                      type="text"
                      maxLength={100}
                      placeholder="Nombre del concepto nuevo"
                      aria-label="Nombre del concepto nuevo"
                      value={item.concepto_cuota || ''}
                      onChange={(event) => actualizarCuota(index, 'concepto_cuota', event.target.value)}
                      required
                    />
                  ) : (
                    <select value={item.id_Cuota || ''} onChange={(event) => actualizarCuota(index, 'id_Cuota', Number(event.target.value))}>
                      {catCuotas.map((cuota) => <option key={cuota.id_cuota} value={cuota.id_cuota}>{cuota.concepto_cuota}</option>)}
                    </select>
                  )}
                  <input
                    type="number"
                    min="0"
                    step="0.01"
                    placeholder="Importe ($ MXN)"
                    aria-label="Importe de la cuota en pesos mexicanos"
                    value={item.importe}
                    onChange={(event) => actualizarCuota(index, 'importe', event.target.value)}
                    required={Boolean(item.nuevoConcepto)}
                  />
                  <button type="button" className="rc-btn-danger" onClick={() => eliminarCuota(index)} aria-label="Eliminar cuota">✕</button>
                </div>
              ))}
              {cuotasAsignadas.length === 0 && <p className="rc-hint">Todavía no hay cuotas agregadas a esta edición.</p>}
              <p className="rc-hint">Los conceptos nuevos se guardan en el catálogo y estarán disponibles para futuros congresos.</p>
            </div>
          </section>

          <section className="rc-card">
            <div className="rc-card-head"><span className="rc-step">06</span><div><h3>Patrocinadores Institucionales</h3><p>Selecciona los patrocinadores de esta edición, edita sus datos o elimínalos permanentemente de todas las ediciones. También puedes registrar uno nuevo.</p></div></div>
            <div className="rc-sponsor-grid">
              {catPatrocinadores.map((patrocinador) => (
                <article className="rc-sponsor-card" key={patrocinador.id_patrocinador}>
                  <label className="rc-sponsor-select">
                    <input type="checkbox" checked={patrocinadoresActivos.includes(patrocinador.id_patrocinador)}
                      onChange={() => togglePatrocinador(patrocinador.id_patrocinador)} />
                    <span>Incluir en esta edición</span>
                  </label>
                  <div className="rc-sponsor-logo">
                    {patrocinador.logo ? <img src={patrocinador.logo} alt={`Logotipo de ${patrocinador.nombre_patrocinador}`} /> : <span>Sin logotipo</span>}
                  </div>
                  <label className="rc-field">
                    <span>Nombre</span>
                    <input type="text" value={patrocinador.nombre_patrocinador || ''}
                      onChange={(event) => actualizarPatrocinadorLocal(patrocinador.id_patrocinador, { nombre_patrocinador: event.target.value })} />
                  </label>
                  <label className="rc-field">
                    <span>Tipo</span>
                    <input type="text" value={patrocinador.tipo || ''}
                      onChange={(event) => actualizarPatrocinadorLocal(patrocinador.id_patrocinador, { tipo: event.target.value })}
                      placeholder="Institucional, empresa..." />
                  </label>
                  <label className="rc-field">
                    <span>Cambiar logotipo</span>
                    <input type="file" accept=".jpg,.jpeg,.png" onChange={(event) => {
                      const file = event.target.files?.[0];
                      if (file) actualizarPatrocinadorLocal(patrocinador.id_patrocinador, { logoFile: file, logo: URL.createObjectURL(file) });
                    }} />
                  </label>
                  <button type="button" className="rc-btn-secondary rc-sponsor-save"
                    onClick={() => guardarCambiosPatrocinador(patrocinador)}>Guardar patrocinador</button>
                  <button type="button" className="rc-btn-danger rc-sponsor-delete"
                    onClick={() => eliminarPatrocinador(patrocinador)}>Eliminar patrocinador</button>
                </article>
              ))}
              {!catPatrocinadores.length && <p className="rc-hint">Aún no hay patrocinadores registrados.</p>}
            </div>
            <div className="rc-check-group rc-new-sponsor-form">
              <h4>Crear patrocinador</h4>
              <div className="rc-new-sponsor-fields">
                <label className="rc-field"><span>Nombre</span>
                  <input value={nuevoPatrocinador.nombre} onChange={(event) => setNuevoPatrocinador((prev) => ({ ...prev, nombre: event.target.value }))} placeholder="Nombre del patrocinador" />
                </label>
                <label className="rc-field"><span>Tipo</span>
                  <input value={nuevoPatrocinador.tipo} onChange={(event) => setNuevoPatrocinador((prev) => ({ ...prev, tipo: event.target.value }))} placeholder="Institucional, empresa, proyecto..." />
                </label>
                <label className="rc-field"><span>Logotipo (JPG/PNG)</span>
                  <input type="file" accept=".jpg,.jpeg,.png" onChange={(event) => setNuevoPatrocinador((prev) => ({ ...prev, logo: event.target.files?.[0] || null }))} />
                </label>
                <button type="button" className="rc-btn-secondary" onClick={crearPatrocinador}>+ Crear patrocinador</button>
              </div>
            </div>
          </section>

          <div className="rc-actions">
            <button type="button" className="rc-btn-secondary" onClick={() => window.history.back()}>Cancelar</button>
            <button type="submit" className="rc-btn-primary" disabled={enviando}>
              {enviando ? 'Guardando Congreso...' : modo === 'editar' ? 'Guardar modificaciones' : 'Registrar y Publicar Congreso'}
            </button>
          </div>
        </form>
      </main>
    </div>
  );
}
